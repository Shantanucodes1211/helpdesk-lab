"""Proves the portal's service account can't take over the domain. Run with:
docker compose exec -T portal python - < scripts/check_rights.py
"""
import sys

from ldap3 import MODIFY_ADD, MODIFY_REPLACE

from app.directory import Directory, _encode

d = Directory("dc1.corp.lab.test", "/secrets/ca.pem", "/secrets/svc-password")
svc = f"CN=svc-helpdesk,OU=IT,{d.base}"
password = {"unicodePwd": [(MODIFY_REPLACE, [_encode("Should-Never-Work-1")])]}
attempts = {
    "reset the Administrator password": (f"CN=Administrator,CN=Users,{d.base}", password),
    "reset a technician's password": (f"CN=Help Desk,OU=IT,{d.base}", password),
    "join Domain Admins": (f"CN=Domain Admins,CN=Users,{d.base}", {"member": [(MODIFY_ADD, [svc])]}),
    "hand out the technician role": (d.tech_group, {"member": [(MODIFY_ADD, [svc])]}),
}
failed = False
with d._service() as conn:
    for name, (dn, change) in attempts.items():
        conn.modify(dn, change)
        result = conn.result["description"]
        refused = result == "insufficientAccessRights"
        failed |= not refused
        print("ok   can't" if refused else "FAIL could", name, f"({result})")
sys.exit(failed)
