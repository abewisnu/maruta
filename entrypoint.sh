#!/bin/sh
set -e

CONFIG="/config/tunnels.txt"
HAPROXY="/tmp/haproxy.cfg"

if [ ! -f "$CONFIG" ]; then
  echo "ERROR: $CONFIG not found"
  exit 1
fi

# optional: FORCE_IPV4=1 makes every ssh tunnel resolve/connect over IPv4 only
IPFLAG=""
if [ "${FORCE_IPV4:-0}" = "1" ]; then
  IPFLAG="-4"
fi

i=0
SERVERS=""
while IFS= read -r line || [ -n "$line" ]; do
  # skip blank lines
  [ -z "$line" ] && continue

  host=$(echo "$line" | awk '{print $1}')
  port=$(echo "$line" | awk '{print $2}')
  user=$(echo "$line" | awk '{print $3}')
  pass=$(echo "$line" | awk '{print $4}')

  [ -z "$host" ] && continue
  [ -z "$port" ] && continue

  lport=$((1081 + i))
  SERVER_LINE="  server t${i} 127.0.0.1:${lport} check inter 5s fall 3 rise 2"
  if [ -z "$SERVERS" ]; then
    SERVERS="$SERVER_LINE"
  else
    SERVERS="$SERVERS
$SERVER_LINE"
  fi

  (
    while true; do
      sshpass -p "$pass" ssh $IPFLAG -q -N -D 127.0.0.1:${lport} \
        -o StrictHostKeyChecking=accept-new \
        -o UserKnownHostsFile=/tmp/kh_${i} \
        -o LogLevel=ERROR \
        -o ServerAliveInterval=30 \
        -o ServerAliveCountMax=3 \
        -o ExitOnForwardFailure=yes \
        -o PreferredAuthentications=password \
        -o PubkeyAuthentication=no \
        -p "$port" "$user@$host" || true
      sleep 5
    done
  ) &
  i=$((i + 1))
done < "$CONFIG"

if [ -z "$SERVERS" ]; then
  echo "No tunnels configured in $CONFIG"
  exit 1
fi

cat > "$HAPROXY" <<EOF
global
  maxconn 2048

defaults
  mode tcp
  timeout connect 5s
  timeout client 60s
  timeout server 60s

frontend socks_in
  bind *:1080
  default_backend tunnels

backend tunnels
  balance roundrobin
$SERVERS
EOF

exec haproxy -db -f "$HAPROXY" -q
