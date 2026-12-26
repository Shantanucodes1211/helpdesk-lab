#!/bin/bash
# Creates the company, then breaks a few things for the practice tickets.
set -euo pipefail
BASE="DC=corp,DC=lab,DC=test"
LAB_PASSWORD="${LAB_PASSWORD:-Welcome-Lab-1!}"
st() { samba-tool "$@" >/dev/null 2>/tmp/seed.err || { echo "samba-tool $1 $2 failed:"; cat /tmp/seed.err; exit 1; }; }

# Accounts stay locked until someone unlocks them.
st domain passwordsettings set --complexity=on --min-pwd-length=10 --history-length=5 \
  --min-pwd-age=0 --max-pwd-age=0 \
  --account-lockout-threshold=5 --account-lockout-duration=0 --reset-account-lockout-after=30

for ou in Staff Groups IT; do st ou add "OU=$ou,$BASE"; done

# Service account for the portal. It may manage objects inside OU=Staff and
# OU=Groups and nothing else. The built-in "Account Operators" group is too
# broad: on Samba its members can reset the domain administrator's password.
( umask 077; echo "Aa1!$(head -c 24 /dev/urandom | base64 | tr -d '/+=')" > /var/lib/samba/lab/svc-password )
st user create svc-helpdesk "$(cat /var/lib/samba/lab/svc-password)" --userou="OU=IT" --description="Help desk portal"
SID=$(samba-tool user show svc-helpdesk --attributes=objectSid | awk '/^objectSid/{print $2}')
for ou in Staff Groups; do
  # list, read, write, create child, validated write, extended rights. No delete.
  st dsacl set --objectdn="OU=$ou,$BASE" --sddl="(A;CI;CCLCSWRPWPLOCRRC;;;$SID)"
done

for g in Finance-Share HR-Share Sales-Share VPN-Users; do st group add "$g" --groupou="OU=Groups"; done
# Kept outside OU=Groups so the portal cannot be used to hand out technician rights.
st group add IT-Helpdesk --groupou="OU=IT"
st user create tech "$LAB_PASSWORD" --userou="OU=IT" --given-name=Help --surname=Desk --job-title="IT Support Technician"
st group addmembers IT-Helpdesk tech

while IFS=, read -r user first last dept title groups; do
  [ "$user" = username ] && continue
  st user create "$user" "$LAB_PASSWORD" --userou="OU=Staff" --given-name="$first" --surname="$last" \
    --department="$dept" --job-title="$title"
  for g in $groups; do st group addmembers "$g" "$user"; done
done < <(tr -d '\r' < /lab/staff.csv)

# Fault: account disabled by mistake. (The lockout is staged in entrypoint.sh.)
st user disable fmoreau
