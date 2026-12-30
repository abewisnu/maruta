#!/usr/bin/env python3
"""Validate tunnels.txt format and optionally check tunnel liveness.

Usage:
    python3 scripts/validate_tunnels.py tunnels.txt [--live]

Format (one per line): HOST PORT USER PASS (space-separated)
Lines starting with '#' and blank lines are ignored.
"""
import re
import shutil
import socket
import subprocess
import sys


def load_lines(path):
    entries = []
    bad = []
    with open(path) as f:
        for n, raw in enumerate(f, 1):
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split()
            if len(parts) != 4:
                bad.append(f"line {n}: expected 4 fields (HOST PORT USER PASS), got {len(parts)}: {line!r}")
                continue
            host, port, user, pw = parts
            if not 1 <= int(port) <= 65535:
                bad.append(f"line {n}: port out of range: {port}")
                continue
            if not all(s for s in (host, user, pw)):
                bad.append(f"line {n}: empty field")
                continue
            entries.append((n, host, port, user, pw))
    return entries, bad


def check_tcp(host, port, timeout=8):
    try:
        with socket.create_connection((host, int(port)), timeout=timeout):
            return True, ""
    except OSError as e:
        return False, str(e)


def check_auth(host, port, user, pw, timeout=15):
    if not shutil.which("sshpass"):
        return None, "sshpass not installed"
    cmd = [
        "sshpass", "-p", pw, "ssh", "-N", "-o", "BatchMode=no",
        "-o", "StrictHostKeyChecking=accept-new",
        "-o", "ConnectTimeout=10", "-o", "PubkeyAuthentication=no",
        "-o", "PreferredAuthentications=password",
        "-p", port, f"{user}@{host}", "exit",
    ]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout + 10)
    ok = r.returncode == 0
    detail = (r.stderr or r.stdout).strip().splitlines()
    return ok, detail[-1] if detail else ""


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    path = sys.argv[1]
    live = "--live" in sys.argv[2:]

    entries, bad = load_lines(path)
    for b in bad:
        print(f"FORMAT-FAIL {b}")
    for n, host, port, user, pw in entries:
        ok, why = check_tcp(host, port)
        print(f"{'OK  ' if ok else 'DEAD'} {host}:{port} (line {n})" + (f" — {why}" if not ok else ""))
        if live:
            aok, awhy = check_auth(host, port, user, pw)
            tag = {True: "AUTH-OK ", False: "AUTH-FAIL", None: "AUTH-SKIP "}[aok]
            print(f"     {tag} {awhy}")

    total = len(entries)
    dead = sum(1 for n, h, p, *_ in entries if not check_tcp(h, p)[0])
    print(f"\n{total} tunnel(s), {dead} unreachable, {len(bad)} format error(s)")
    return 1 if (bad or dead == total and total) else 0


if __name__ == "__main__":
    sys.exit(main())
