#!/usr/bin/env python3
"""End-to-end test against a running lab. Needs only Python.

It solves the seven checked practice tickets, so run it on a fresh lab and
reset afterwards: docker compose down -v
"""
import html
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from http.cookiejar import CookieJar

URL = os.environ.get("URL", "http://localhost:8080")
LAB = os.environ.get("LAB_PASSWORD", "Welcome-Lab-1!")
FIX = "Found the cause in the domain and fixed it (smoke test)."
failures = 0


class Browser:
    def __init__(self):
        self.open = urllib.request.build_opener(
            urllib.request.ProxyHandler({}), urllib.request.HTTPCookieProcessor(CookieJar())).open
        self.csrf = ""

    def go(self, path, **form):
        data = urllib.parse.urlencode({"csrf": self.csrf, **form}).encode() if form else None
        try:
            r = self.open(URL + path, data, timeout=30)
        except urllib.error.HTTPError as e:
            r = e
        page = html.unescape(r.read().decode())
        found = re.search(r'name="csrf" value="([^"]+)"', page)
        self.csrf = found.group(1) if found else ""
        return page

    def login(self, username, password):
        return self.go("/login", username=username, password=password)


def check(name, passed):
    global failures
    failures += not passed
    print("ok  " if passed else "FAIL", name)


tech = Browser()
check("technician signs in", "Report" in tech.login("tech", LAB))
staff = Browser()
check("locked account is refused", "didn't work" in staff.login("akhan", LAB))
check("disabled account is refused", "didn't work" in staff.login("fmoreau", LAB))

for n in range(1, 8):
    check(f"ticket {n} can't be resolved while broken",
          "Not fixed yet" in tech.go(f"/tickets/{n}/resolve", resolution=FIX))

tech.go("/accounts/akhan/unlock", ticket=1)
page = tech.go("/accounts/bokafor/reset", ticket=2)
temporary = re.search(r'class="secret">([^<]+)', page).group(1)
tech.go("/accounts/clindqvist/add-group", group="Finance-Share", ticket=3)
page = tech.go("/accounts/new", username="dnovak", first="Dan", last="Novak", department="Sales", title="", ticket=4)
check("new account gets a temporary password", 'class="secret"' in page)
check("the same account can't be created twice",
      "already exists" in tech.go("/accounts/new", username="dnovak", first="Dan", last="Novak"))
for group in ("Sales-Share", "VPN-Users"):
    tech.go("/accounts/dnovak/add-group", group=group, ticket=4)
    tech.go("/accounts/egarcia/remove-group", group=group, ticket=5)
tech.go("/accounts/egarcia/disable", ticket=5)
tech.go("/accounts/fmoreau/enable", ticket=6)
tech.go("/accounts/gtanaka/remove-group", group="HR-Share", ticket=7)
for n in range(1, 8):
    check(f"ticket {n} resolves once fixed", "Ticket resolved" in tech.go(f"/tickets/{n}/resolve", resolution=FIX))

check("unlocked user signs in", "Your tickets" in Browser().login("akhan", LAB))
check("re-enabled user signs in", "Your tickets" in Browser().login("fmoreau", LAB))
check("leaver can't sign in", "didn't work" in Browser().login("egarcia", LAB))
check("old password stops working", "didn't work" in Browser().login("bokafor", LAB))
ben = Browser()
check("temporary password must be changed", "Choose a new password" in ben.login("bokafor", temporary))
check("weak password is refused by the domain", "rejected that password" in ben.go("/password", new="short", again="short"))
check("new password is accepted", "Password changed" in ben.go("/password", new="My-Own-Pass-77", again="My-Own-Pass-77"))
check("user signs in with the new password", "Your tickets" in ben.login("bokafor", "My-Own-Pass-77"))
check("staff can't open Accounts", "Not allowed" in ben.go("/accounts"))
check("IT accounts are out of reach", "Nothing here" in tech.go("/accounts/tech"))
check("report counts the work", re.search(r"<dt>Resolved</dt><dd>7</dd>", tech.go("/report")) is not None)

print(f"\n{failures} failed" if failures else "\nAll passed")
sys.exit(bool(failures))
