#!/bin/sh
# Container healthcheck: healthy only when haproxy is listening AND at least
# one tunnel backend is UP (queried via the haproxy stats socket).
set -eu

nc -z 127.0.0.1 1080

# `show stat` CSV: 1=pxname 2=svname 18=status
# a backend row looks like: tunnels,t0,0,0,...,0,DOWN,...
printf 'show stat\n' | socat - UNIX-CONNECT:/tmp/haproxy.sock 2>/dev/null \
  | awk -F, '$1 == "tunnels" && $2 != "BACKEND" && $18 == "UP" { found = 1 }
             END { exit !found }'
