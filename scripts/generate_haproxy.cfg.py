#!/usr/bin/env python3
"""Generate a standalone haproxy.cfg from tunnels.txt (HOST PORT USER PASS per line).

Mirrors the config the entrypoint writes at runtime (health check, redispatch,
retry-on conn-failure, log to stderr) so it can be used for offline inspection.

Usage:
    LOAD_BALANCE=roundrobin python3 scripts/generate_haproxy.cfg.py [tunnels.txt] [haproxy.cfg]
"""
import os
import sys


def main() -> int:
    src = sys.argv[1] if len(sys.argv) > 1 else "tunnels.txt"
    dst = sys.argv[2] if len(sys.argv) > 2 else "haproxy.cfg"

    mode = os.environ.get("LOAD_BALANCE", "roundrobin").lower()
    if mode in ("failover", "primary", "standby", "fifo"):
        balance = "first"
    elif mode in ("leastconn", "lc"):
        balance = "leastconn"
    elif mode in ("source", "sticky"):
        balance = "source"
    else:
        balance = "roundrobin"

    servers = []
    with open(src) as f:
        for line in f:
            parts = line.split()
            if len(parts) != 4 or line.lstrip().startswith("#"):
                continue
            lport = 1081 + len(servers)
            servers.append(
                f"  server t{len(servers)} 127.0.0.1:{lport} check inter 2s fall 2 rise 1"
            )

    if not servers:
        print("no tunnels found", file=sys.stderr)
        return 1

    cfg = (
        "global\n"
        "  maxconn 4096\n"
        "  log stderr format raw local0\n"
        "  stats socket /tmp/haproxy.sock mode 600 level admin\n"
        "\n"
        "defaults\n"
        "  mode tcp\n"
        "  log global\n"
        "  option tcplog\n"
        "  timeout connect 3s\n"
        "  timeout client 600s\n"
        "  timeout server 600s\n"
        "  retries 2\n"
        "  option redispatch\n"
        "  retry-on conn-failure\n"
        "\n"
        "frontend socks_in\n"
        "  bind *:1080\n"
        "  default_backend tunnels\n"
        "\n"
        "backend tunnels\n"
        f"  balance {balance}\n"
        + "\n".join(servers)
        + "\n"
    )

    with open(dst, "w") as f:
        f.write(cfg)
    print(f"wrote {dst} with {len(servers)} backends (balance={balance})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
