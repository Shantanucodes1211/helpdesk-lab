"""Everything the portal does to Active Directory, over verified LDAPS."""
import re
import secrets
import ssl
from contextlib import contextmanager
from dataclasses import dataclass, field

from ldap3 import MODIFY_ADD, MODIFY_DELETE, MODIFY_REPLACE, NONE, SUBTREE, Connection, Server, Tls
from ldap3.core.exceptions import LDAPException
from ldap3.utils.conv import escape_filter_chars
from ldap3.utils.dn import escape_rdn

USERNAME = re.compile(r"[a-z0-9][a-z0-9._-]{0,19}")
DISABLED = 0x2
NORMAL_ACCOUNT = 0x200
LOCKED = 0x10
USER_ATTRIBUTES = [
    "sAMAccountName", "displayName", "givenName", "sn", "department", "title",
    "userAccountControl", "msDS-User-Account-Control-Computed", "pwdLastSet", "memberOf",
]
# Active Directory counts time in 100 ns steps from the year 1601.
EPOCH_1601 = 11644473600


class DirectoryError(Exception):
    """A message that is safe to show to a technician."""


@dataclass
class User:
    username: str
    first: str
    last: str
    department: str
    title: str
    enabled: bool
    locked: bool
    password_set_at: int  # 0 means the user must choose a new password
    groups: list = field(default_factory=list)
    dn: str = ""

    @property
    def name(self):
        return f"{self.first} {self.last}".strip() or self.username


def temporary_password():
    # No characters that are easy to mix up when read out over the phone.
    letters = "abcdefghjkmnpqrstuvwxyz"
    block = lambda: "".join(secrets.choice(letters) for _ in range(4))
    return f"{block().capitalize()}-{block()}-{secrets.randbelow(9000) + 1000}"


def _encode(password):
    return f'"{password}"'.encode("utf-16-le")


class Directory:
    def __init__(self, host, ca_file, password_file, port=636):
        self.host, self.port = host, port
        self.ca_file, self.password_file = ca_file, password_file
        self.base = "DC=corp,DC=lab,DC=test"
        self.staff = f"OU=Staff,{self.base}"
        self.group_ou = f"OU=Groups,{self.base}"
        self.tech_group = f"CN=IT-Helpdesk,OU=IT,{self.base}"

    def _connection(self, username, password):
        tls = Tls(validate=ssl.CERT_REQUIRED, ca_certs_file=self.ca_file,
                  valid_names=["dc1.corp.lab.test"])
        server = Server(self.host, port=self.port, use_ssl=True, get_info=NONE, tls=tls,
                        connect_timeout=5)
        return Connection(server, f"{username}@corp.lab.test", password, receive_timeout=10)

    @contextmanager
    def _service(self):
        try:
            with open(self.password_file) as f:
                conn = self._connection("svc-helpdesk", f.read().strip())
            if not conn.bind():
                raise DirectoryError("The portal could not sign in to the domain controller.")
            try:
                yield conn
            finally:
                conn.unbind()
        except (LDAPException, OSError) as e:
            raise DirectoryError("The domain controller is not responding.") from e

    def authenticate(self, username, password):
        """Return 'ok', 'must_change' or 'invalid'."""
        # An empty password would be an anonymous bind, which always succeeds.
        if not USERNAME.fullmatch(username) or not password:
            return "invalid"
        try:
            conn = self._connection(username, password)
            if conn.bind():
                conn.unbind()
                return "ok"
        except (LDAPException, OSError) as e:
            raise DirectoryError("The domain controller is not responding.") from e
        # 773: the password is right, but has to be changed before first use.
        return "must_change" if "data 773" in (conn.result.get("message") or "") else "invalid"

    def role(self, username):
        """Return 'tech', 'staff', or None if the account may not use the portal."""
        with self._service() as conn:
            conn.search(self.base, f"(&(objectClass=user)(sAMAccountName={escape_filter_chars(username)}))",
                        attributes=["userAccountControl", "memberOf"])
            entries = _entries(conn)
        if not entries:
            return None
        attrs = entries[0]["attributes"]
        if int(_one(attrs, "userAccountControl", 0)) & DISABLED:
            return None
        groups = {dn.lower() for dn in attrs.get("memberOf") or []}
        return "tech" if self.tech_group.lower() in groups else "staff"

    def users(self, query=""):
        q = escape_filter_chars(query.strip())
        match = f"(|(sAMAccountName=*{q}*)(displayName=*{q}*)(department=*{q}*))" if q else ""
        with self._service() as conn:
            conn.search(self.staff, f"(&(objectClass=user){match})", SUBTREE,
                        attributes=USER_ATTRIBUTES, size_limit=200)
            return sorted((_user(e) for e in _entries(conn)), key=lambda u: u.name)

    def user(self, username):
        with self._service() as conn:
            return self._find(conn, username)

    def _find(self, conn, username):
        # Only OU=Staff is searched, so IT and built-in accounts are out of reach here.
        conn.search(self.staff, f"(&(objectClass=user)(sAMAccountName={escape_filter_chars(username)}))",
                    SUBTREE, attributes=USER_ATTRIBUTES)
        found = _entries(conn)
        return _user(found[0]) if found else None

    def _require(self, conn, username):
        user = self._find(conn, username)
        if user is None:
            raise DirectoryError(f"There is no staff account called {username}.")
        return user

    def groups(self):
        with self._service() as conn:
            conn.search(self.group_ou, "(objectClass=group)", attributes=["cn"])
            return sorted(_one(e["attributes"], "cn", "") for e in _entries(conn))

    def _modify(self, conn, dn, changes):
        if not conn.modify(dn, changes):
            message = conn.result.get("message") or ""
            if "0000052D" in message:
                raise DirectoryError(
                    "The domain rejected that password. Use at least 10 characters with upper case, "
                    "lower case and a number, and don't reuse a recent one.")
            raise DirectoryError(f"The domain refused the change ({conn.result['description']}).")

    def create(self, username, first, last, department, title):
        if not USERNAME.fullmatch(username):
            raise DirectoryError("Usernames use lower-case letters, numbers, dots and dashes, up to 20 characters.")
        password = temporary_password()
        name = f"{first} {last}"
        attributes = {
            "sAMAccountName": username, "userPrincipalName": f"{username}@corp.lab.test",
            "givenName": first, "sn": last, "displayName": name,
            "unicodePwd": _encode(password), "userAccountControl": str(NORMAL_ACCOUNT), "pwdLastSet": "0",
        }
        attributes |= {k: v for k, v in (("department", department), ("title", title)) if v}
        with self._service() as conn:
            if not conn.add(f"CN={escape_rdn(name)},{self.staff}",
                            ["top", "person", "organizationalPerson", "user"], attributes):
                if conn.result["description"] in ("entryAlreadyExists", "constraintViolation"):
                    raise DirectoryError("An account with that name or username already exists.")
                raise DirectoryError(f"The domain refused the new account ({conn.result['description']}).")
        return password

    def reset_password(self, username):
        password = temporary_password()
        with self._service() as conn:
            user = self._require(conn, username)
            self._modify(conn, user.dn, {"unicodePwd": [(MODIFY_REPLACE, [_encode(password)])],
                                         "pwdLastSet": [(MODIFY_REPLACE, ["0"])]})
        return password

    def set_password(self, username, password):
        with self._service() as conn:
            user = self._require(conn, username)
            self._modify(conn, user.dn, {"unicodePwd": [(MODIFY_REPLACE, [_encode(password)])],
                                         "pwdLastSet": [(MODIFY_REPLACE, ["-1"])]})

    def unlock(self, username):
        with self._service() as conn:
            user = self._require(conn, username)
            self._modify(conn, user.dn, {"lockoutTime": [(MODIFY_REPLACE, ["0"])]})

    def set_enabled(self, username, enabled):
        with self._service() as conn:
            user = self._require(conn, username)
            conn.search(user.dn, "(objectClass=user)", attributes=["userAccountControl"])
            flags = int(_one(_entries(conn)[0]["attributes"], "userAccountControl", NORMAL_ACCOUNT))
            flags = flags & ~DISABLED if enabled else flags | DISABLED
            self._modify(conn, user.dn, {"userAccountControl": [(MODIFY_REPLACE, [str(flags)])]})

    def set_membership(self, username, group, member):
        with self._service() as conn:
            user = self._require(conn, username)
            if (group in user.groups) == member:
                return
            self._modify(conn, f"CN={escape_rdn(group)},{self.group_ou}",
                         {"member": [(MODIFY_ADD if member else MODIFY_DELETE, [user.dn])]})


def _entries(conn):
    return [e for e in conn.response or [] if e.get("type") == "searchResEntry"]


def _one(attributes, name, default):
    value = attributes.get(name)
    if isinstance(value, (list, tuple)):
        value = value[0] if value else None
    return default if value is None else value


def _user(entry):
    a = entry["attributes"]
    set_at = int(_one(a, "pwdLastSet", 0))
    return User(
        username=_one(a, "sAMAccountName", ""),
        first=_one(a, "givenName", ""), last=_one(a, "sn", ""),
        department=_one(a, "department", ""), title=_one(a, "title", ""),
        enabled=not int(_one(a, "userAccountControl", 0)) & DISABLED,
        locked=bool(int(_one(a, "msDS-User-Account-Control-Computed", 0)) & LOCKED),
        password_set_at=set_at // 10_000_000 - EPOCH_1601 if set_at > 0 else 0,
        groups=sorted(re.match(r"CN=([^,]+)", dn).group(1) for dn in a.get("memberOf") or []),
        dn=entry["dn"],
    )
