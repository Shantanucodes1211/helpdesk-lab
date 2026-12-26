#!/bin/bash
# Builds the CORP domain on first start, then runs it in the foreground.
set -euo pipefail

STATE=/var/lib/samba
CONF=$STATE/lab/smb.conf
DONE=$STATE/lab/seeded
SECRETS=/secrets
PORTAL_GID=10001

rm -f /run/lab-ready
mkdir -p /etc/samba

if [ ! -f "$DONE" ]; then
  echo "First start: building the CORP domain (about a minute)"
  # A half-finished earlier attempt cannot be resumed, so start clean.
  find "$STATE" -mindepth 1 -delete
  mkdir -p "$STATE/private" "$STATE/lab"
  rm -f /etc/samba/smb.conf
  # Nobody needs the Administrator password: 'docker compose exec dc samba-tool'
  # already runs as root on the domain controller.
  samba-tool domain provision --realm=CORP.LAB.TEST --domain=CORP \
    --host-name=dc1 --server-role=dc --dns-backend=SAMBA_INTERNAL \
    --adminpass="Aa1!$(head -c 24 /dev/urandom | base64 | tr -d '/+=')" \
    --option="vfs objects = dfs_samba4 acl_xattr xattr_tdb" >/tmp/provision.log 2>&1 \
    || { cat /tmp/provision.log; exit 1; }
  for share in Finance HR Sales; do
    cat >> /etc/samba/smb.conf <<CONF

[$share]
	path = /srv/shares/$share
	read only = No
	valid users = @"CORP\\$share-Share"
	force user = root
CONF
  done
  mv /etc/samba/smb.conf "$CONF"
  ln -s "$CONF" /etc/samba/smb.conf
  /lab/seed.sh

  # Samba's own certificate lacks the key identifiers that strict clients such
  # as Python 3.13 require, so make a small CA and a certificate that has them.
  TLS=$STATE/private/tls
  mkdir -p "$TLS"
  ( umask 077; cd "$TLS"
    openssl req -x509 -newkey rsa:3072 -nodes -days 3650 -subj "/CN=CORP lab CA" \
      -keyout ca-key.pem -out ca.pem \
      -addext "keyUsage=critical,keyCertSign,cRLSign"
    openssl req -newkey rsa:3072 -nodes -subj "/CN=dc1.corp.lab.test" -keyout key.pem -out dc.csr
    openssl x509 -req -in dc.csr -CA ca.pem -CAkey ca-key.pem -CAcreateserial -days 3650 -out cert.pem \
      -extfile <(printf '%s\n' "subjectAltName=DNS:dc1.corp.lab.test" "basicConstraints=critical,CA:FALSE" \
        "extendedKeyUsage=serverAuth" "subjectKeyIdentifier=hash" "authorityKeyIdentifier=keyid")
    rm -f ca-key.pem dc.csr ca.srl
  ) 2>/tmp/tls.log || { cat /tmp/tls.log; exit 1; }
fi
ln -sf "$CONF" /etc/samba/smb.conf

for share in Finance HR Sales; do
  mkdir -p "/srv/shares/$share"
  echo "You can read the $share share, so your group membership works." \
    > "/srv/shares/$share/welcome.txt"
done

samba --foreground --no-process-group &
SAMBA=$!
trap 'kill -TERM $SAMBA; wait $SAMBA' TERM INT

for _ in $(seq 60); do
  [ -f "$STATE/private/tls/ca.pem" ] && smbclient -N -L localhost >/dev/null 2>&1 && break
  sleep 1
done

# The portal verifies the domain controller's certificate against this CA.
install -m 0644 "$STATE/private/tls/ca.pem" "$SECRETS/ca.pem"
install -m 0640 -g "$PORTAL_GID" "$STATE/lab/svc-password" "$SECRETS/svc-password"

if [ ! -f "$DONE" ]; then
  # Lock an account the way it really happens: too many wrong passwords.
  for _ in $(seq 6); do
    smbclient //localhost/netlogon -U 'CORP\akhan%not-the-password' -c quit >/dev/null 2>&1 || true
  done
  touch "$DONE"
fi
touch /run/lab-ready
echo "Domain CORP is ready"
wait $SAMBA
