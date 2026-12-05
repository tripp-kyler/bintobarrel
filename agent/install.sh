#!/usr/bin/env bash
# Installs (or updates) the Bin to Bottle site agent on a Debian or Ubuntu box. Run from this folder:
#
#   sudo ./install.sh              the agent, as a locked-down background service
#   sudo ./install.sh --opcua      also OPC UA support, for sites that read through Kepware or similar
#   sudo ./install.sh --harden     also automatic security updates, a firewall that refuses all incoming
#                                  connections except SSH, and clock sync
#
# Then pair it with the code from Setup → Connected equipment in the app:
#   sudo b2b-agent pair https://<ref>.supabase.co ABCDE-23456
#   sudo systemctl start b2b-agent
set -euo pipefail
cd "$(dirname "$0")"
[ "$(id -u)" -eq 0 ] || { echo "Run with sudo."; exit 1; }
OPCUA=0; HARDEN=0
for a in "$@"; do
  case "$a" in
    --opcua) OPCUA=1 ;;
    --harden) HARDEN=1 ;;
    *) echo "Unknown option $a"; exit 1 ;;
  esac
done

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

if [ "$HARDEN" -eq 1 ]; then
  echo "== hardening"
  apt-get install -y -qq unattended-upgrades ufw systemd-timesyncd >/dev/null
  dpkg-reconfigure -f noninteractive unattended-upgrades
  systemctl enable --now systemd-timesyncd >/dev/null 2>&1 || true
  ufw --force default deny incoming >/dev/null
  ufw --force default allow outgoing >/dev/null
  ufw limit ssh >/dev/null
  ufw --force enable >/dev/null
fi

echo
echo "Bin to Bottle agent $(/opt/b2b-agent/bin/b2b-agent version) installed."
if [ -f /etc/b2b-agent/agent.json ]; then
  echo "Already paired; the service has been restarted. Check it with: b2b-agent status"
else
  echo "Next: sudo b2b-agent pair https://<ref>.supabase.co <pairing code>   then   sudo systemctl start b2b-agent"
fi
