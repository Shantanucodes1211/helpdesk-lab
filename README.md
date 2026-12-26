# Help desk lab

I'm going for IT support jobs and wanted somewhere to practise, so this is a pretend company that runs on one computer. It has staff accounts, shared folders and a help desk website with twelve tickets waiting.

Seven of those tickets are about things that really are broken. Amira's account is locked, Clara can't open the Finance folder, and someone in Sales can read HR files. You can't close one of these until you've fixed it, because the website checks first.

I have taken the help of AI while building this project.
![The ticket list](docs/images/tickets.png)

## Running it

Install [Docker Desktop](https://www.docker.com/products/docker-desktop/) first (on Linux, Docker Engine with Compose is fine). Then:

```bash
git clone https://github.com/Shantanucodes1211/helpdesk-lab.git
cd helpdesk-lab
docker compose up -d --build --wait
```

It takes a few minutes the first time. When it's done, go to <http://localhost:8080> and sign in as `tech` with the password `Welcome-Lab-1!`. To see what an ordinary employee sees, sign in as `hwilson` with the same password.

To stop it without losing your work:

```bash
docker compose down
```

To wipe everything and break it all again:

```bash
docker compose down -v
```

If something else is already using port 8080, copy `.env.example` to `.env` and change `PORT`.

## The tickets

1. Amira is locked out after a holiday
2. Ben forgot his password
3. Clara gets "access denied" on the Finance folder
4. Dan starts on Monday and needs an account
5. Elena leaves today
6. Felix can't sign in after someone's clean-up
7. Goro in Sales can open HR files
8. A strange email asks Ines for a password
9. The second-floor printer is offline
10. The meeting room Wi-Fi keeps dropping
11. Goro's laptop takes ten minutes to start
12. The VPN connects but the shared drives don't open

The website checks 1 to 7 before it lets you close them. It can't check the rest, since there's no real printer or Wi-Fi in here. Those are for practising how you'd find the problem and write it up.

![Trying to close a ticket too early](docs/images/ticket.png)

There are eight short guides on the website if you get stuck. The Report page keeps count of what you've done.

## Checking a fix by hand

The shared folders work too. Try this before you fix ticket 3 and you'll be refused. Try it again afterwards and you'll get a welcome message.

```bash
docker compose exec dc smbclient //localhost/Finance -U 'CORP\clindqvist%Welcome-Lab-1!' -c 'get welcome.txt -'
```

You can look up any account from the command line as well:

```bash
docker compose exec dc samba-tool user show akhan
```

## How it works

There are two containers. One runs Samba as an Active Directory domain controller and holds the accounts and shared folders. The other is the website, written in Python with Flask and SQLite, which talks to the first over an encrypted connection.

Samba isn't Windows Server, so you won't find Server Manager or the Group Policy editor here. Accounts, groups, lockouts and password rules behave much as they do on Windows.

One surprise was the *Account Operators* group. It's the usual choice for help desk rights, but on Samba its members can reset the domain administrator's password. The website uses an account that can only change staff accounts and access groups, and `scripts/check_rights.py` tests that it can't do more.

Please don't put this on the internet. The password is written on this page, and the lab is set up to be reachable only from your own computer.

## The PowerShell script

`powershell/New-LabUsers.ps1` creates accounts from a CSV file. It's meant for a real Windows domain controller, or a PC with the Active Directory tools. So far it has only been tested with stand-in commands, so run it with `-WhatIf` first to see what it would do:

```powershell
.\New-LabUsers.ps1 -Path .\new-starters.csv -OrganizationalUnit "OU=Staff,DC=corp,DC=lab,DC=test" -WhatIf
```

## Tests

```bash
cd portal && pip install -r requirements.txt pytest && PYTHONPATH=. pytest
```

`python3 scripts/smoke.py` tests the whole lab while it's running. It solves tickets 1 to 7 for you, so reset the lab afterwards if you want to do them yourself.

The font is Atkinson Hyperlegible, which comes with [its own license](portal/app/static/FONT-LICENSE.txt).
