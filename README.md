# Help desk lab

A small company IT environment that runs on one computer: a real Active Directory domain, a help desk portal, and twelve support tickets to work through. Seven of them are faults planted in the domain, and a ticket can't be resolved until the domain shows it's fixed.

![Ticket list](docs/images/tickets.png)

## Run it

You need [Docker Desktop](https://www.docker.com/products/docker-desktop/) (Windows or Mac) or Docker Engine with Compose (Linux).

```bash
git clone REPO_URL
cd helpdesk-lab
docker compose up -d --build --wait
```

The first start downloads and builds everything, so give it a few minutes. Then open <http://localhost:8080>.

| Sign in as | Username | Password |
|---|---|---|
| Technician | `tech` | `Welcome-Lab-1!` |
| Employee | `hwilson` | `Welcome-Lab-1!` |

Stop it and keep your work:

```bash
docker compose down
```

Start over with every fault back in place (this deletes your tickets):

```bash
docker compose down -v
```

If port 8080 is taken, copy `.env.example` to `.env` and change `PORT`.

## What you can do

- **Tickets:** priorities, due times, assignment, replies, technician-only notes and written resolutions
- **Accounts:** unlock, reset passwords, create, enable, disable, and change group membership in Active Directory
- **Guides:** eight troubleshooting articles
- **Report:** tickets resolved, resolved on time, and every kind of domain change made

![A ticket that is not fixed yet](docs/images/ticket.png)

## The tickets

| Ticket | Skill | Checked in the domain |
|---|---|---|
| 1. Locked out after holiday | Account lockout | Yes |
| 2. Forgot my password | Reset with forced change | Yes |
| 3. Access denied on Finance | Group-based access | Yes |
| 4. New starter | Onboarding | Yes |
| 5. Employee leaves today | Offboarding | Yes |
| 6. Can't sign in after a clean-up | Disabled or locked? | Yes |
| 7. Sales can open HR files | Least privilege | Yes |
| 8 to 12. Phishing, printer, Wi-Fi, slow laptop, VPN | Written diagnosis | No |

Tickets 8 to 12 describe problems a container can't have. They're for practising how to write up a diagnosis.

## See the access change for yourself

The Finance, HR and Sales file shares are real too. Before you fix ticket 3 this is refused, and afterwards it prints a welcome message:

```bash
docker compose exec dc smbclient //localhost/Finance -U 'CORP\clindqvist%Welcome-Lab-1!' -c 'get welcome.txt -'
```

You can also inspect the domain from the command line:

```bash
docker compose exec dc samba-tool user show akhan
```

## How it fits together

```
Browser ──> portal (Python, Flask, SQLite) ──LDAPS──> dc (Samba Active Directory)
  localhost only                                       corp.lab.test, file shares
```

- The domain controller is Samba, which speaks the same protocols as Windows Server. It isn't Windows, so there is no Group Policy editor or Server Manager here.
- The portal's service account can change staff accounts and access groups, and nothing else. The built-in *Account Operators* group was too broad: on Samba, its members could reset the domain administrator's password. `scripts/check_rights.py` proves that this is blocked.
- The portal checks the domain controller's certificate on every connection.
- Temporary passwords are shown once and never stored or logged. Account changes are recorded with who made them and for which ticket.

This is a training lab with a published password. It only listens on your own computer. Don't put it on the internet.

## Windows Server script

`powershell/New-LabUsers.ps1` creates accounts from a CSV file on a Windows domain controller, or a PC with the Active Directory tools. Preview it first with `-WhatIf`:

```powershell
.\New-LabUsers.ps1 -Path .\new-starters.csv -OrganizationalUnit "OU=Staff,DC=corp,DC=lab,DC=test" -WhatIf
```

## Tests

```bash
cd portal && pip install -r requirements.txt pytest && PYTHONPATH=. pytest
```

`python3 scripts/smoke.py` tests the running lab from start to finish. It solves tickets 1 to 7, so use it on a fresh lab and reset afterwards.

The bundled Atkinson Hyperlegible font has [its own license](portal/app/static/FONT-LICENSE.txt).
