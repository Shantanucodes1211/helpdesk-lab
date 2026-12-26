FROM ubuntu:24.04
RUN apt-get update \
 && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
      samba samba-ad-dc samba-ad-provision samba-dsdb-modules samba-vfs-modules \
      winbind openssl smbclient python3-samba ldb-tools \
 && rm -rf /var/lib/apt/lists/* /etc/samba/smb.conf
COPY entrypoint.sh seed.sh staff.csv /lab/
RUN chmod +x /lab/*.sh
HEALTHCHECK --interval=5s --timeout=5s --retries=30 --start-period=60s \
  CMD test -f /run/lab-ready && smbclient -N -L localhost >/dev/null 2>&1
ENTRYPOINT ["/lab/entrypoint.sh"]
