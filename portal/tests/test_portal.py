"""Rules of the portal itself. scripts/smoke.py covers the real domain."""
import re

import pytest

from app import create_app
from app.directory import Directory, User, temporary_password


class FakeDirectory:
    def __init__(self):
        self.roles = {"tech": "tech", "akhan": "staff", "bokafor": "staff"}
        self.people = {u: User(u, u.title(), "Test", "Finance", "", True, u == "akhan", 1, [], "") for u in ("akhan", "bokafor")}

    def authenticate(self, username, password):
        return "ok" if username in self.roles and password == "right" else "invalid"

    def role(self, username):
        return self.roles.get(username)

    def user(self, username):
        return self.people.get(username)

    def users(self, q=""):
        return list(self.people.values())

    def groups(self):
        return ["Finance-Share"]

    def unlock(self, username):
        self.people[username].locked = False

    def reset_password(self, username):
        return "Temp-word-1234"


@pytest.fixture
def directory():
    return FakeDirectory()


@pytest.fixture
def app(tmp_path, directory):
    return create_app({"DATABASE": str(tmp_path / "t.db")}, directory)


class Person:
    def __init__(self, app, username):
        self.c = app.test_client()
        assert self.c.post("/login", data={"username": username, "password": "right"}).status_code == 302

    def get(self, path):
        return self.c.get(path)

    def post(self, path, **data):
        token = re.search(r'name="csrf" value="([^"]+)"', self.c.get("/guides").text).group(1)
        return self.c.post(path, data={"csrf": token, **data}, follow_redirects=True)


@pytest.fixture
def tech(app):
    return Person(app, "tech")


@pytest.fixture
def akhan(app):
    return Person(app, "akhan")


def test_everything_needs_sign_in(app):
    for path in ("/", "/tickets/1", "/tickets/new", "/accounts", "/guides", "/report"):
        assert app.test_client().get(path).location == "/login"


def test_wrong_password_is_refused(app):
    assert app.test_client().post("/login", data={"username": "akhan", "password": "wrong"}).status_code == 401


def test_staff_see_only_their_own_tickets(akhan):
    assert akhan.get("/tickets/1").status_code == 200  # opened by akhan
    assert akhan.get("/tickets/2").status_code == 404  # opened by bokafor
    assert "Forgot my password" not in akhan.get("/?q=password").text


@pytest.mark.parametrize("path", ["/accounts/bokafor/reset", "/accounts/new", "/tickets/1/resolve",
                                  "/tickets/1/take", "/tickets/1/update"])
def test_staff_cannot_do_technician_work(akhan, path):
    assert akhan.post(path).status_code == 403


def test_internal_notes_are_hidden_from_staff(tech, akhan):
    tech.post("/tickets/1/notes", body="suspicious sign-ins", internal="1")
    tech.post("/tickets/1/notes", body="looking into it")
    page = akhan.get("/tickets/1").text
    assert "looking into it" in page and "suspicious sign-ins" not in page


def test_staff_cannot_mark_a_note_internal(tech, akhan):
    akhan.post("/tickets/1/notes", body="from amira", internal="1")
    assert "only technicians see this" not in tech.get("/tickets/1").text


def test_forms_need_the_csrf_token(tech):
    assert tech.c.post("/tickets/1/take").status_code == 403
    assert tech.c.post("/tickets/1/take", data={"csrf": "x"}).status_code == 403


def test_other_host_names_are_refused(app):
    assert app.test_client().get("/login", headers={"Host": "evil.example"}).status_code == 400


def test_ticket_cannot_be_resolved_before_the_fault_is_fixed(tech):
    fix = "Unlocked the account after confirming identity."
    assert "still locked" in tech.post("/tickets/1/resolve", resolution=fix).text
    tech.post("/accounts/akhan/unlock", ticket="1")
    page = tech.post("/tickets/1/resolve", resolution=fix).text
    assert "Ticket resolved" in page and "Unlocked account" in page


def test_resolution_has_to_say_something(tech):
    assert "Explain the cause" in tech.post("/tickets/9/resolve", resolution="fixed").text


def test_temporary_password_is_shown_once_and_never_logged(tech):
    assert "Temp-word-1234" in tech.post("/accounts/bokafor/reset").text
    assert "Temp-word-1234" not in tech.get("/accounts/bokafor").text


def test_unknown_group_is_refused(tech):
    assert tech.post("/accounts/akhan/add-group", group="Domain Admins").status_code == 400


def test_losing_the_technician_role_takes_effect(tech, directory, monkeypatch):
    monkeypatch.setattr("app.auth.ROLE_TTL", -1)
    directory.roles["tech"] = "staff"
    assert tech.get("/accounts").status_code == 403
    directory.roles["tech"] = None
    assert tech.get("/").location == "/login"


def test_sign_out_ends_the_session_on_the_server(app, tech):
    token = tech.c.get_cookie("helpdesk_session").value
    tech.post("/logout")
    thief = app.test_client()
    thief.set_cookie("helpdesk_session", token)
    assert thief.get("/").location == "/login"


def test_text_from_users_is_escaped(akhan):
    page = akhan.post("/tickets/new", title="<script>alert(1)</script>", description="x",
                      category="Network", impact="slowed").text
    assert "<script>" not in page and "&lt;script&gt;" in page


def test_empty_password_never_reaches_the_domain():
    d = Directory("unused.invalid", "/none", "/none")
    assert d.authenticate("tech", "") == "invalid"
    assert d.authenticate("*)(cn=*", "x") == "invalid"


def test_temporary_passwords_meet_the_policy():
    p = temporary_password()
    assert len(p) >= 10 and re.search("[A-Z]", p) and re.search("[a-z]", p) and re.search(r"\d", p)
