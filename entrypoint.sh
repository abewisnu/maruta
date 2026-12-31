#!/bin/sh
set -eu

CONFIG="/config/tunnels.txt"
HAPROXY="/tmp/haproxy.cfg"
HAPLOG="/tmp/haproxy.log"
HAPSOCK="/tmp/haproxy.sock"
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

# IDLE_TIMEOUT: haproxy client/server idle timeout in seconds (default 600)
IDLE_TIMEOUT="${IDLE_TIMEOUT:-600}"
case "$IDLE_TIMEOUT" in
  ''|*[!0-9]*)
    echo "ERROR: IDLE_TIMEOUT must be a number of seconds (got '$IDLE_TIMEOUT')"
    exit 1
    ;;
esac

# LOAD_BALANCE: roundrobin (default) | failover (first tunnel wins, rest are standby)
#               leastconn (send new connections to the tunnel with fewest active)
#               source    (sticky: same client IP always exits via the same tunnel)
LOAD_BALANCE="${LOAD_BALANCE:-roundrobin}"
case "$LOAD_BALANCE" in
  roundrobin|rr) BALANCE="roundrobin" ;;
  failover|primary|standby|fifo) BALANCE="first" ;;
  leastconn|lc) BALANCE="leastconn" ;;
  source|sticky) BALANCE="source" ;;
  *)
    echo "ERROR: unsupported LOAD_BALANCE='$LOAD_BALANCE' (use: roundrobin | failover | leastconn | source)"
    exit 1
    ;;
esac

# STATS: 0 (default) | 1 -> haproxy serves a web stats page (container-internal
# port STATS_PORT, default 8404). Publish it from docker-compose when enabled.
STATS="${STATS:-0}"
STATS_PORT="${STATS_PORT:-8404}"
case "$STATS" in
  0|1) ;;
  *)
    echo "ERROR: STATS must be 0 or 1 (got '$STATS')"
    exit 1
    ;;
esac
case "$STATS_PORT" in
  ''|*[!0-9]*)
    echo "ERROR: STATS_PORT must be a number (got '$STATS_PORT')"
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
SEEN=""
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

  # one tunnel per host:user — skip duplicates
  key="${host}:${user}"
  case " ${SEEN} " in
    *" $key "*)
      say "skip duplicate tunnel ${user}@${host} (line ${lineno})"
      continue
      ;;
  esac
  SEEN=" ${SEEN} ${key} "

  # known_hosts per host, not per slot: reordering tunnels.txt never
  # mixes host keys, and a changed host key is one file to delete
  kh="${KNOWN_DIR}/${host}.kh"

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
      # no -q: ssh errors (auth failure, refused) stay visible in docker logs
      SSHPASS="$pass" sshpass -e ssh $IPFLAG -N -D 127.0.0.1:${lport} \
        -o StrictHostKeyChecking=accept-new \
        -o UserKnownHostsFile="${kh}" \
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

# optional web stats page; docker-compose publishes it on 127.0.0.1 only
if [ "$STATS" = "1" ]; then
  STATS_BLOCK="listen stats
  mode http
  bind *:${STATS_PORT}
  stats enable
  stats uri /
  stats refresh 5s"
else
  STATS_BLOCK=""
fi

cat > "$HAPROXY" <<EOF
global
  maxconn 4096
  log stderr format raw local0
  stats socket ${HAPSOCK} mode 600 level admin

defaults
  mode tcp
  log global
  option tcplog
  timeout connect 3s
  timeout client ${IDLE_TIMEOUT}s
  timeout server ${IDLE_TIMEOUT}s
  retries 2
  option redispatch
  retry-on conn-failure

frontend socks_in
  bind *:1080
  default_backend tunnels

backend tunnels
  balance $BALANCE
$SERVERS

$STATS_BLOCK
EOF

say "starting haproxy on :1080 (balance=$BALANCE, idle_timeout=${IDLE_TIMEOUT}s)"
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
# TERM/INT: stop (docker restart policy decides what happens next)
# HUP: clean exit so `docker kill -s HUP` becomes "reload config and restart"
trap cleanup TERM INT HUP
wait "$HAPID"
