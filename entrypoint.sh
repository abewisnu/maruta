#!/bin/sh
set -e

CONFIG="/config/tunnels.txt"
HAPROXY="/tmp/haproxy.cfg"

say() { printf "%s [maruta] %s\n" "$(date '+%Y-%m-%dT%H:%M:%S%z')" "$*"; }

if [ ! -f "$CONFIG" ]; then
  echo "ERROR: $CONFIG not found"
  exit 1
fi

# FORCE_IPV4=1 -> every ssh tunnel connects over IPv4 only
IPFLAG=""
if [ "${FORCE_IPV4:-0}" = "1" ]; then
  IPFLAG="-4"
fi

# LOAD_BALANCE: roundrobin (default) | failover (first tunnel wins, rest are standby)
LOAD_BALANCE="${LOAD_BALANCE:-roundrobin}"
case "$LOAD_BALANCE" in
  roundrobin|rr) BALANCE="roundrobin" ;;
  failover|primary|standby|fifo) BALANCE="first" ;;
  *)
    echo "ERROR: unsupported LOAD_BALANCE='$LOAD_BALANCE' (use: roundrobin | failover)"
    exit 1
    ;;
esac

i=0
SERVERS=""
while IFS= read -r line || [ -n "$line" ]; do
  # skip blank lines and comments
  [ -z "$line" ] && continue
  case "$line" in \#*) continue ;; esac

  host=$(echo "$line" | awk '{print $1}')
  port=$(echo "$line" | awk '{print $2}')
  user=$(echo "$line" | awk '{print $3}')
  pass=$(echo "$line" | awk '{print $4}')

  [ -z "$host" ] && continue
  [ -z "$port" ] && continue

  lport=$((1081 + i))
  SERVER_LINE="  server t${i} 127.0.0.1:${lport} check inter 2s fall 2 rise 1"
  if [ -z "$SERVERS" ]; then
    SERVERS="$SERVER_LINE"
  else
    SERVERS="$SERVERS
$SERVER_LINE"
  fi

  (
    while true; do
      say "tunnel t${i} starting: ${user}@${host}:${port} -> 127.0.0.1:${lport}"
      sshpass -p "$pass" ssh $IPFLAG -q -N -D 127.0.0.1:${lport} \
        -o StrictHostKeyChecking=accept-new \
        -o UserKnownHostsFile=/tmp/kh_${i} \
        -o LogLevel=ERROR \
        -o ServerAliveInterval=15 \
        -o ServerAliveCountMax=2 \
        -o ExitOnForwardFailure=yes \
        -o PreferredAuthentications=password \
        -o PubkeyAuthentication=no \
        -p "$port" "$user@$host" || true
      say "tunnel t${i} closed, respawn in 3s"
      sleep 3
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
  maxconn 4096
  log stderr format raw local0

defaults
  mode tcp
  log global
  option tcplog
  timeout connect 3s
  timeout client 60s
  timeout server 60s
  retries 2
  option redispatch
  retry-on conn-failure

frontend socks_in
  bind *:1080
  default_backend tunnels

backend tunnels
  balance $BALANCE
$SERVERS
EOF

say "starting haproxy on :1080 (balance=$BALANCE)"
# haproxy only logs to a regular file when run in foreground; tail it into container stdout
: > /tmp/haproxy.log
haproxy -db -f "$HAPROXY" >> /tmp/haproxy.log 2>&1 &
HAPID=$!
tail -n +1 -f /tmp/haproxy.log &
wait $HAPID
