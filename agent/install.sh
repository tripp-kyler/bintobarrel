#!/usr/bin/env bash
# Installs (or updates) the Bin to Bottle site agent on a Debian or Ubuntu box. Run from this folder:
#
#   sudo ./install.sh              the agent, as a locked-down background service
#   sudo ./install.sh --opcua      also OPC UA support, for sites that read through Kepware or similar
#   sudo ./install.sh --harden     also automatic security updates, a firewall that refuses all incoming
#                                  connections except SSH, and clock sync
#   sudo ./install.sh --support --ssh-keys support_keys.pub
#                                  also the remote support tunnel (WireGuard, opened from the app when needed) and a
#                                  "b2b" login for support people with only those SSH keys. Add --tunnel-ssh-only to
#                                  refuse SSH from the plant network once the tunnel works (with --harden).
#
# Then pair it with the code from Setup → Connected equipment in the app:
#   sudo b2b-agent pair https://<ref>.supabase.co ABCDE-23456
#   sudo systemctl start b2b-agent
set -euo pipefail
cd "$(dirname "$0")"
[ "$(id -u)" -eq 0 ] || { echo "Run with sudo."; exit 1; }
OPCUA=0; HARDEN=0; SUPPORT=0; SSH_KEYS=""; TUNNEL_ONLY=0
while [ $# -gt 0 ]; do
  case "$1" in
    --opcua) OPCUA=1 ;;
    --harden) HARDEN=1 ;;
    --support) SUPPORT=1 ;;
    --ssh-keys) SSH_KEYS=$2; shift ;;
    --tunnel-ssh-only) TUNNEL_ONLY=1 ;;
    *) echo "Unknown option $1"; exit 1 ;;
  esac
  shift
done
[ -z "$SSH_KEYS" ] || [ -s "$SSH_KEYS" ] || { echo "--ssh-keys: can't read $SSH_KEYS"; exit 1; }

echo "== packages"
apt-get update -qq
apt-get install -y -qq python3 python3-venv ca-certificates >/dev/null

echo "== service user and folders"
id b2b-agent >/dev/null 2>&1 || useradd --system --home-dir /var/lib/b2b-agent --no-create-home --shell /usr/sbin/nologin b2b-agent
install -d -m 0750 -o root -g b2b-agent /etc/b2b-agent
install -d -m 0700 -o b2b-agent -g b2b-agent /var/lib/b2b-agent
[ -f /etc/b2b-agent/agent.json ] && chown b2b-agent:b2b-agent /etc/b2b-agent/agent.json && chmod 0600 /etc/b2b-agent/agent.json

echo "== agent"
[ -d /opt/b2b-agent ] || python3 -m venv /opt/b2b-agent
/opt/b2b-agent/bin/pip install -q --upgrade pip
if [ "$OPCUA" -eq 1 ]; then /opt/b2b-agent/bin/pip install -q --upgrade ".[opcua]"; else /opt/b2b-agent/bin/pip install -q --upgrade .; fi
ln -sf /opt/b2b-agent/bin/b2b-agent /usr/local/bin/b2b-agent
install -m 0644 b2b-agent.service /etc/systemd/system/b2b-agent.service
systemctl daemon-reload
systemctl enable b2b-agent >/dev/null
systemctl try-restart b2b-agent || true

if [ "$SUPPORT" -eq 1 ]; then
  echo "== remote support"
  apt-get install -y -qq wireguard-tools openssh-server >/dev/null
  install -m 0755 support/b2b-support /usr/local/sbin/b2b-support
  install -m 0644 support/b2b-support.path support/b2b-support-apply.service support/b2b-support-apply.timer /etc/systemd/system/
  systemctl daemon-reload
  # SSH: keys only, no root, no passwords
  install -d -m 0755 /etc/ssh/sshd_config.d
  printf 'PasswordAuthentication no\nKbdInteractiveAuthentication no\nPermitRootLogin no\n' > /etc/ssh/sshd_config.d/10-b2b.conf
  systemctl reload ssh 2>/dev/null || systemctl reload sshd 2>/dev/null || true
  if [ -n "$SSH_KEYS" ]; then
    id b2b >/dev/null 2>&1 || useradd --create-home --shell /bin/bash b2b
    passwd -l b2b >/dev/null
    install -d -m 0700 -o b2b -g b2b /home/b2b/.ssh
    install -m 0600 -o b2b -g b2b "$SSH_KEYS" /home/b2b/.ssh/authorized_keys
    echo 'b2b ALL=(ALL) NOPASSWD:ALL' > /etc/sudoers.d/b2b-support && chmod 0440 /etc/sudoers.d/b2b-support
    visudo -cf /etc/sudoers.d/b2b-support >/dev/null || { rm -f /etc/sudoers.d/b2b-support; echo "sudoers check failed"; exit 1; }
  fi
  PUB=$(b2b-support keygen)
fi

if [ "$HARDEN" -eq 1 ]; then
  echo "== hardening"
  apt-get install -y -qq unattended-upgrades ufw systemd-timesyncd >/dev/null
  dpkg-reconfigure -f noninteractive unattended-upgrades
  systemctl enable --now systemd-timesyncd >/dev/null 2>&1 || true
  ufw --force default deny incoming >/dev/null
  ufw --force default allow outgoing >/dev/null
  if [ "$SUPPORT" -eq 1 ]; then ufw allow in on b2b-support to any port 22 proto tcp >/dev/null; fi
  if [ "$TUNNEL_ONLY" -eq 1 ]; then ufw delete limit ssh >/dev/null 2>&1 || true; else ufw limit ssh >/dev/null; fi
  ufw --force enable >/dev/null
fi

echo
echo "Bin to Bottle agent $(/opt/b2b-agent/bin/b2b-agent version) installed."
if [ "$SUPPORT" -eq 1 ]; then
  echo
  echo "Remote support: this box's tunnel key is"
  echo "  $PUB"
  echo "On the support hub run:  hub.sh add-box <company> <box name> $PUB"
  echo "then run the enroll command it prints here."
fi
if [ -f /etc/b2b-agent/agent.json ]; then
  echo "Already paired; the service has been restarted. Check it with: b2b-agent status"
else
  echo "Next: sudo b2b-agent pair https://<ref>.supabase.co <pairing code>   then   sudo systemctl start b2b-agent"
fi
