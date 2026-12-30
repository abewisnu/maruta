#!/usr/bin/env python3
"""Generate haproxy.cfg from tunnels.txt (HOST PORT USER PASS per line).

Usage:
    python3 scripts/generate_haproxy.cfg.py [tunnels.txt] [haproxy.cfg]
"""
import sys


def main() -> int:
    src = sys.argv[1] if len(sys.argv) > 1 else "tunnels.txt"
    dst = sys.argv[2] if len(sys.argv) > 2 else "haproxy.cfg"

    servers = []
    with open(src) as f:
        for i, line in enumerate(f):
            parts = line.split()
            if len(parts) != 4 or line.lstrip().startswith("#"):
                continue
            lport = 1081 + len(servers)
            servers.append(
                f"  server t{len(servers)} 127.0.0.1:{lport} check inter 5s fall 3 rise 2"
            )

    if not servers:
        print("no tunnels found", file=sys.stderr)
        return 1

    cfg = """global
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
""" + "\n".join(servers) + "\n"

    with open(dst, "w") as f:
        f.write(cfg)
    print(f"wrote {dst} with {len(servers)} backends")
    return 0


if __name__ == "__main__":
    sys.exit(main())
