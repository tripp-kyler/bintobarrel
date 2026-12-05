#!/usr/bin/env bash
# Bin to Bottle support hub: a small WireGuard server that support people and site boxes both connect out to.
# Run as root on a fresh Debian 12 server (a $4-6 a month droplet is plenty).
#
#   hub.sh setup <public host name or IP> [port]    install WireGuard and the firewall, make the hub's key
#   hub.sh add-support <name> <public key>          a support person's laptop (they keep their private key)
#   hub.sh add-box <company> <box> <public key>     a site box (from "b2b-support keygen" on the box)
#   hub.sh remove <name>                            take a person or box off the hub
#   hub.sh list                                     who is on the hub and when they last connected
#
# Addresses: boxes 10.77.0.2 - 10.77.127.254, support people 10.77.255.2 - 10.77.255.254.
# The firewall lets support people reach a box's SSH port (and ping it). Nothing else crosses the hub: boxes can't
# reach each other or support people, and nothing reaches the plant networks behind the boxes.
set -euo pipefail
DIR=${HUB_DIR:-/etc/wireguard}
WG=${HUB_WG:-wg}
SYSTEMCTL=${HUB_SYSTEMCTL:-systemctl}
NFT_CONF=${HUB_NFT_CONF:-/etc/nftables.conf}
PEERS=$DIR/peers.tsv     # kind  name  address  public key
die() { echo "hub.sh: $*" >&2; exit 1; }
key_ok() { [[ "$1" =~ ^[A-Za-z0-9+/]{43}=$ ]] || die "that doesn't look like a WireGuard public key"; }
name_ok() { [[ "$1" =~ ^[a-z0-9][a-z0-9-]{0,39}$ ]] || die "names are lower-case letters, digits and dashes: $1"; }
hub_pub() { "$WG" pubkey < "$DIR/hub.key"; }
endpoint() { cat "$DIR/endpoint"; }

next_ip() { # $1 = box | support
  local used; used=$(cut -f3 "$PEERS" 2>/dev/null || true)
  if [ "$1" = support ]; then
    for i in $(seq 2 254); do grep -qx "10.77.255.$i" <<<"$used" || { echo "10.77.255.$i"; return; }; done
  else
    for n in $(seq 2 32766); do local ip="10.77.$((n / 256)).$((n % 256))"
      [ $((n % 256)) -eq 0 ] || [ $((n % 256)) -eq 255 ] && continue
      grep -qx "$ip" <<<"$used" || { echo "$ip"; return; }; done
  fi
  die "no addresses left"
}

write_conf() {
  local port kind name ip pub; port=$(cut -d: -f2 <<<"$(endpoint)")
  { echo "# Bin to Bottle support hub. Written by hub.sh from peers.tsv; edits here are overwritten."
    echo "[Interface]"; echo "Address = 10.77.0.1/16"; echo "ListenPort = $port"; echo "PrivateKey = $(cat "$DIR/hub.key")"
    while IFS=$'\t' read -r kind name ip pub; do
      [ -n "$kind" ] || continue
      printf '\n[Peer]\n# %s %s\nPublicKey = %s\nAllowedIPs = %s/32\n' "$kind" "$name" "$pub" "$ip"
    done < "$PEERS"
  } > "$DIR/wg0.conf.new"
  chmod 0600 "$DIR/wg0.conf.new"; mv "$DIR/wg0.conf.new" "$DIR/wg0.conf"
  if [ -d /sys/class/net/wg0 ]; then "$WG" syncconf wg0 <(wg-quick strip wg0); fi
}

case "${1:-}" in
  setup)
    host=${2:-}; port=${3:-51820}
    [[ "$host" =~ ^[A-Za-z0-9.-]+$ ]] || die "give the hub's public host name or IP"
    [[ "$port" =~ ^[0-9]{2,5}$ ]] || die "bad port"
    if [ -z "${HUB_DIR:-}" ]; then
      apt-get update -qq && apt-get install -y -qq wireguard nftables unattended-upgrades >/dev/null
      dpkg-reconfigure -f noninteractive unattended-upgrades
      echo 'net.ipv4.ip_forward=1' > /etc/sysctl.d/90-b2b-hub.conf && sysctl -q --system
    fi
    install -d -m 0700 "$DIR"
    [ -s "$DIR/hub.key" ] || (umask 077; "$WG" genkey > "$DIR/hub.key")
    echo "$host:$port" > "$DIR/endpoint"; touch "$PEERS"; chmod 0600 "$PEERS"
    cat > "$NFT_CONF" <<NFT
#!/usr/sbin/nft -f
# Bin to Bottle support hub firewall (written by hub.sh setup).
flush ruleset
table inet b2b {
  chain input {
    type filter hook input priority 0; policy drop;
    iif lo accept
    ct state established,related accept
    udp dport $port accept                      # WireGuard
    tcp dport 22 accept                         # SSH to the hub itself: limit to your own address with a cloud firewall
    iifname "wg0" ip saddr 10.77.255.0/24 icmp type echo-request accept
  }
  chain forward {
    type filter hook forward priority 0; policy drop;
    ct state established,related accept
    # support people may reach a box's SSH port, and ping it. Nothing else crosses the hub.
    iifname "wg0" oifname "wg0" ip saddr 10.77.255.0/24 ip daddr 10.77.0.0/17 tcp dport 22 accept
    iifname "wg0" oifname "wg0" ip saddr 10.77.255.0/24 ip daddr 10.77.0.0/17 icmp type echo-request accept
  }
  chain output { type filter hook output priority 0; policy accept; }
}
NFT
    write_conf
    if [ -z "${HUB_DIR:-}" ]; then
      "$SYSTEMCTL" enable --now nftables; nft -f "$NFT_CONF"
      "$SYSTEMCTL" enable --now wg-quick@wg0
    fi
    echo "Hub ready at $host:$port. Hub public key: $(hub_pub)"
    ;;
  add-support|add-box)
    if [ "$1" = add-support ]; then kind=support; name=${2:-}; pub=${3:-}; else kind=box; name="${2:-}/${3:-}"; pub=${4:-}; name_ok "${2:-}"; name_ok "${3:-}"; fi
    [ "$kind" = support ] && name_ok "$name"
    key_ok "$pub"
    [ -f "$DIR/hub.key" ] || die "run hub.sh setup first"
    cut -f2 "$PEERS" | grep -qx "$name" && die "$name is already on the hub (hub.sh remove it first)"
    cut -f4 "$PEERS" | grep -qx "$pub" && die "that key is already on the hub"
    ip=$(next_ip "$kind")
    printf '%s\t%s\t%s\t%s\n' "$kind" "$name" "$ip" "$pub" >> "$PEERS"
    write_conf
    if [ "$kind" = box ]; then
      echo "Added box $name at $ip. On the box, run:"
      echo "  sudo b2b-support enroll --address $ip/32 --hub-key $(hub_pub) --endpoint $(endpoint)"
    else
      cat <<CFG
Added $name at $ip. Their WireGuard config (they fill in their own private key):

[Interface]
Address = $ip/32
PrivateKey = <their private key>

[Peer]
PublicKey = $(hub_pub)
Endpoint = $(endpoint)
AllowedIPs = 10.77.0.0/17
PersistentKeepalive = 25
CFG
    fi
    ;;
  remove)
    name=${2:-}; [ -n "$name" ] || die "who?"
    grep -qP "^[a-z]+\t\Q$name\E\t" "$PEERS" || die "$name isn't on the hub"
    grep -vP "^[a-z]+\t\Q$name\E\t" "$PEERS" > "$PEERS.new" || true
    mv "$PEERS.new" "$PEERS"; chmod 0600 "$PEERS"; write_conf; echo "Removed $name."
    ;;
  list)
    while IFS=$'\t' read -r kind name ip pub; do
      [ -n "$kind" ] || continue
      seen=$("$WG" show wg0 latest-handshakes 2>/dev/null | awk -v k="$pub" '$1==k{print $2}')
      printf '%-8s %-40s %-14s %s\n' "$kind" "$name" "$ip" "$([ -n "${seen:-}" ] && [ "$seen" != 0 ] && date -d "@$seen" '+last seen %F %R' || echo 'not connected yet')"
    done < "$PEERS"
    ;;
  *) sed -n '2,15p' "$0" | sed 's/^# \{0,1\}//'; exit 1 ;;
esac
