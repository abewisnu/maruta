#!/usr/bin/env python3
"""Validate tunnels.txt format and optionally check tunnel liveness.

Usage:
    python3 scripts/validate_tunnels.py tunnels.txt          # format only
    python3 scripts/validate_tunnels.py tunnels.txt --live   # format + reachability/auth

Format (one per line): HOST PORT USER PASS (space-separated)
Lines starting with '#' and blank lines are ignored.
"""
import os
import shutil
import socket
import subprocess
import sys


def load_lines(path):
    entries, bad = [], []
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
            if not port.isdigit() or not (1 <= int(port) <= 65535):
                bad.append(f"line {n}: invalid port: {port}")
                continue
            if not all((host, user, pw)):
                bad.append(f"line {n}: empty field")
                continue
            entries.append((n, host, port, user, pw))
    seen, dups = set(), []
    for n, host, port, user, pw in entries:
        key = (host, user)
        if key in seen:
            dups.append(f"line {n}: duplicate tunnel {user}@{host} (skipped at runtime)")
        seen.add(key)
    return entries, bad, dups


def check_tcp(host, port, timeout=8):
    try:
        with socket.create_connection((host, int(port)), timeout=timeout):
            return True, ""
    except OSError as e:
        return False, str(e)


def check_auth(host, port, user, pw):
    if not shutil.which("sshpass"):
        return None, "sshpass not installed"
    cmd = [
        "sshpass", "-e", "ssh",
        "-o", "StrictHostKeyChecking=accept-new",
        "-o", "ConnectTimeout=10",
        "-o", "PubkeyAuthentication=no",
        "-o", "PreferredAuthentications=password",
        "-p", port, f"{user}@{host}", "exit",
    ]
    env = dict(os.environ, SSHPASS=pw)
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=25, env=env)
    except subprocess.TimeoutExpired:
        return False, "timeout"
    ok = r.returncode == 0
    detail = (r.stderr or r.stdout).strip().splitlines()
    return ok, detail[-1] if detail else ""


def main():
    args = sys.argv[1:]
    if not args:
        print(__doc__)
        return 2
    path = args[0]
    live = "--live" in args[1:]

    entries, bad, dups = load_lines(path)
    for b in bad:
        print(f"FORMAT-FAIL {b}")
    for d in dups:
        print(f"WARN  {d}")

    dead = 0
    for n, host, port, user, pw in entries:
        if not live:
            print(f"OK   {host}:{port} (line {n})")
            continue
        ok, why = check_tcp(host, port)
        if not ok:
            dead += 1
            print(f"DEAD {host}:{port} (line {n}) — {why}")
            continue
        aok, awhy = check_auth(host, port, user, pw)
        tag = {True: "AUTH-OK ", False: "AUTH-FAIL", None: "AUTH-SKIP"}[aok]
        print(f"OK   {host}:{port} (line {n}) {tag} {awhy}")

    print(f"\n{len(entries)} tunnel(s), {dead} unreachable, {len(bad)} format error(s)")
    return 1 if bad or (live and entries and dead == len(entries)) else 0


if __name__ == "__main__":
    sys.exit(main())
