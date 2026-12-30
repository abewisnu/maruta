#!/bin/sh
set -eu

CONFIG="/config/tunnels.txt"
HAPROXY="/tmp/haproxy.cfg"
HAPLOG="/tmp/haproxy.log"
KNOWN_DIR="${KNOWN_HOSTS_DIR:-/data/known_hosts}"
LOG_MAX_BYTES=2097152   # rotate/truncate haproxy log at 2 MiB
MAX_BACKOFF=60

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

mkdir -p "$KNOWN_DIR" 2>/dev/null || true
if [ ! -w "$KNOWN_DIR" ]; then
  KNOWN_DIR="/tmp"
fi

set -f   # no globbing while splitting tunnels.txt lines
lineno=0
i=0
SERVERS=""
while IFS= read -r line || [ -n "$line" ]; do
  lineno=$((lineno + 1))
  # skip blank lines and comments
  case "$line" in
    ''|\#*) continue ;;
  esac

  # shellcheck disable=SC2086
  set -- $line
  if [ "$#" -lt 4 ]; then
    say "skip invalid line (need HOST PORT USER PASS): $*"
    continue
  fi
  if [ "$#" -gt 4 ]; then
    say "warning: line ${lineno} has extra fields (passwords cannot contain spaces); using first 4"
  fi
  host=$1; port=$2; user=$3; pass=$4
  case "$port" in
    ''|*[!0-9]*) say "skip invalid port: $port"; continue ;;
  esac

  lport=$((1081 + i))
  SERVER_LINE="  server t${i} 127.0.0.1:${lport} check inter 2s fall 2 rise 1"
  if [ -z "$SERVERS" ]; then
    SERVERS="$SERVER_LINE"
  else
    SERVERS="$SERVERS
$SERVER_LINE"
  fi

  (
    SSHPID=""
    trap 'if [ -n "$SSHPID" ]; then kill "$SSHPID" 2>/dev/null; fi; exit 0' TERM INT
    backoff=3
    while true; do
      started=$(date +%s)
      say "tunnel t${i} starting: ${user}@${host}:${port} -> 127.0.0.1:${lport}"
      SSHPASS="$pass" sshpass -e ssh $IPFLAG -q -N -D 127.0.0.1:${lport} \
        -o StrictHostKeyChecking=accept-new \
        -o UserKnownHostsFile="${KNOWN_DIR}/kh_${i}" \
        -o LogLevel=ERROR \
        -o ServerAliveInterval=15 \
        -o ServerAliveCountMax=2 \
        -o ExitOnForwardFailure=yes \
        -o PreferredAuthentications=password \
        -o PubkeyAuthentication=no \
        -p "$port" "$user@$host" &
      SSHPID=$!
      rc=0
      wait "$SSHPID" || rc=$?
      uptime=$(( $(date +%s) - started ))
      if [ "$uptime" -ge 30 ]; then
        backoff=3
      fi
      say "tunnel t${i} closed (rc=${rc}, up=${uptime}s), retry in ${backoff}s"
      sleep "$backoff"
      if [ "$uptime" -lt 30 ]; then
        backoff=$((backoff * 2))
        [ "$backoff" -gt "$MAX_BACKOFF" ] && backoff=$MAX_BACKOFF
      fi
    done
  ) &
  TUNNEL_PIDS="${TUNNEL_PIDS:-} $!"
  i=$((i + 1))
done < "$CONFIG"

if [ -z "$SERVERS" ]; then
  echo "No valid tunnels configured in $CONFIG"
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
  timeout client 300s
  timeout server 300s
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
# haproxy closes its own stdio in foreground; log to a regular file and tail it
: > "$HAPLOG"
haproxy -db -f "$HAPROXY" >> "$HAPLOG" 2>&1 &
HAPID=$!
tail -F -n +1 "$HAPLOG" &
TAILPID=$!

# bounded log growth: truncate the file when it exceeds LOG_MAX_BYTES
(
  while sleep 10; do
    size=$(wc -c < "$HAPLOG" 2>/dev/null || echo 0)
    if [ "$size" -gt "$LOG_MAX_BYTES" ]; then
      : > "$HAPLOG"
    fi
  done
) &
ROTATEPID=$!

cleanup() {
  # stop the log rotator first so it cannot truncate a file we are still writing
  kill -TERM "$ROTATEPID" 2>/dev/null
  kill -TERM "$HAPID" "$TAILPID" 2>/dev/null
  for p in $TUNNEL_PIDS; do kill -TERM "$p" 2>/dev/null; done
  wait "$HAPID" 2>/dev/null || true
  exit 0
}
trap cleanup TERM INT
wait "$HAPID"
