"""Practice tickets. Where a fault lives in the domain, a check looks at the
domain itself, so a ticket cannot be resolved until it is really fixed."""
import time

SLA_HOURS = {1: 4, 2: 8, 3: 24, 4: 72}

# key, requester, category, priority, title, description
TICKETS = [
    ("lockout", "akhan", "Account", 2, "Locked out after coming back from holiday",
     "Back from two weeks off and I couldn't remember my password, so I tried a few. Now it says my "
     "account is locked. I've remembered it since, so I don't need a new one, I just need to get in."),
    ("forgotten", "bokafor", "Account", 2, "Forgot my password",
     "I moved desks and can't find the note I had my password on (I know, I know). Can I get a new "
     "one? I've got a client call at 2."),
    ("missing-access", "clindqvist", "Access", 2, "Access denied on the Finance folder",
     "I moved to Finance this week. When I open the Finance share it says access denied. Amira Khan is"
     " my manager and she's fine with me having it."),
    ("new-starter", "hwilson", "Account", 3, "New starter on Monday: Dan Novak",
     "Dan Novak starts in Sales on Monday as a Sales Representative. Can you set up an account for "
     "him? Username dnovak please. He'll need the Sales share and VPN."),
    ("leaver", "hwilson", "Security", 1, "Elena Garcia leaves today",
     "Elena Garcia (egarcia) finishes at noon today. Please make sure she can't sign in after that and"
     " take her out of all the access groups. Don't delete the account, we may still need her files."),
    ("disabled", "hwilson", "Account", 2, "Felix can't sign in since yesterday's clean-up",
     "Felix Moreau (fmoreau) says his password gets refused. He definitely still works here! Did "
     "someone switch off the wrong account?"),
    ("excess-access", "hwilson", "Security", 1, "Someone in Sales can open HR files",
     "Goro Tanaka just told me he can see the HR share. He shouldn't be able to. Please take that "
     "away, but he still needs the Sales one."),
    ("phishing", "isilva", "Security", 1, "Strange email asking me to confirm my password",
     "Got an email saying my mailbox is full, with a link to a sign-in page. The address ends in corp-"
     "support.example. I did click the link, sorry, but I didn't type anything."),
    ("printer", "isilva", "Hardware", 3, "Second-floor printer shows offline",
     "Nobody on the second floor can print since this morning. The printer is on and the screen looks "
     "normal to me."),
    ("slow-wifi", "bokafor", "Network", 3, "Wi-Fi keeps dropping in the meeting room",
     "Video calls freeze every few minutes in the small meeting room. It's fine at my desk."),
    ("slow-laptop", "gtanaka", "Hardware", 4, "Laptop takes ten minutes to start",
     "It's been getting worse for weeks. The fan never stops either. I turn it on and go and make "
     "coffee."),
    ("vpn", "akhan", "Network", 3, "VPN connects but no shared drives",
     "Working from home. The VPN says connected but none of the shared drives open. Websites are fine."),
]


def seed(db):
    if db.execute("SELECT 1 FROM tickets LIMIT 1").fetchone():
        return
    now = int(time.time())
    with db:
        for key, requester, category, priority, title, description in TICKETS:
            db.execute(
                "INSERT INTO tickets (title, description, category, priority, requester, created_at, due_at, scenario)"
                " VALUES (?,?,?,?,?,?,?,?)",
                (title, description, category, priority, requester, now, now + SLA_HOURS[priority] * 3600, key))


def problem(directory, ticket):
    """Return what is still wrong in the domain, or None if nothing is."""
    check = CHECKS.get(ticket["scenario"])
    return check(directory, ticket) if check else None


def _lockout(d, _t):
    return "The account akhan is still locked." if d.user("akhan").locked else None


def _forgotten(d, t):
    set_at = d.user("bokafor").password_set_at
    if set_at and set_at < t["created_at"]:
        return "The password for bokafor has not been reset since this ticket came in."


def _missing_access(d, _t):
    if "Finance-Share" not in d.user("clindqvist").groups:
        return "clindqvist is not in Finance-Share."


def _new_starter(d, _t):
    user = d.user("dnovak")
    if user is None:
        return "There is no account called dnovak yet."
    if not user.enabled:
        return "The account dnovak is disabled."
    missing = {"Sales-Share", "VPN-Users"} - set(user.groups)
    if missing:
        return f"dnovak is missing from {' and '.join(sorted(missing))}."
    extra = set(user.groups) - {"Sales-Share", "VPN-Users"}
    if extra:
        return f"dnovak has access nobody asked for: {', '.join(sorted(extra))}."


def _leaver(d, _t):
    user = d.user("egarcia")
    if user.enabled:
        return "egarcia can still sign in."
    if user.groups:
        return f"egarcia is still in {', '.join(user.groups)}."


def _disabled(d, _t):
    return None if d.user("fmoreau").enabled else "The account fmoreau is still disabled."


def _excess_access(d, _t):
    groups = d.user("gtanaka").groups
    if "HR-Share" in groups:
        return "gtanaka is still in HR-Share."
    if "Sales-Share" not in groups:
        return "gtanaka has lost Sales-Share, which should have stayed."


CHECKS = {
    "lockout": _lockout, "forgotten": _forgotten, "missing-access": _missing_access,
    "new-starter": _new_starter, "leaver": _leaver, "disabled": _disabled, "excess-access": _excess_access,
}
