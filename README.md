# maruta

Local SOCKS5 proxy: many SSH tunnels, one `ip:port` endpoint. Round-robin or failover balancing, auto-respawn, health-checked.

## What it does

- Reads `tunnels.txt` (one `HOST PORT USER PASS` per line).
- Opens one SSH dynamic forward (`ssh -D`) per line on `127.0.0.1:1081+i`.
- haproxy (tcp mode) load-balances them on `:1080`, published as `127.0.0.1:18080`.
- Balancing mode is selectable via `.env`: `roundrobin` (default) or `failover`.
- Dead tunnels are skipped automatically (health check every 2s, `fall 2 rise 1`).

```
client ──socks5──> 127.0.0.1:18080 ──> haproxy :1080 ──> 127.0.0.1:1081 (ssh-D host1)
                                                        ├─> 127.0.0.1:1082 (ssh-D host2)
                                                        └─> 127.0.0.1:1083 (ssh-D host3)
```

## Usage

```sh
# 1. copy and fill credentials
cp tunnels.example.txt tunnels.txt
chmod 600 tunnels.txt

# 2. build & run
docker compose up -d --build

# 3. verify
curl -s --max-time 15 -x socks5h://127.0.0.1:18080 https://ifconfig.me
```

Rotate exit IP: run curl multiple times — round-robin cycles through tunnels.

## Connect it to a client / proxy pool

Any SOCKS5 client or proxy pool can use the single endpoint:

```
socks5://127.0.0.1:18080
```

If the consumer runs inside Docker, use `socks5://host.docker.internal:18080`
(Linux needs `extra_hosts: ["host.docker.internal:host-gateway"]`).

## Adding / removing tunnels

Edit `tunnels.txt`, then:

```sh
docker compose up -d --build --force-recreate tunnel-lb
```

The entrypoint reads `tunnels.txt` only at startup.

## Configuration (`.env`)

```sh
cp .env.example .env
```

| Variable | Default | Purpose |
|---|---|---|
| `LOAD_BALANCE` | `roundrobin` | `roundrobin` = each request cycles through tunnels; `failover` = first tunnel is primary, others hot standby |
| `FORCE_IPV4` | `0` | `1` = every tunnel uses `ssh -4` (IPv4 only) |

Changing `.env` requires `docker compose up -d --force-recreate tunnel-lb` to take effect.

## Scripts

| Script | Purpose |
|---|---|
| `scripts/validate_tunnels.py` | validate `tunnels.txt` format, optionally live check with `--live` |
| `scripts/generate_haproxy.cfg.py` | optional — generate a standalone `haproxy.cfg` from `tunnels.txt`; the entrypoint already generates its own config at startup |

Example:

```sh
python3 scripts/validate_tunnels.py tunnels.example.txt
python3 scripts/validate_tunnels.py tunnels.txt --live
```

## Config / files

| File | Purpose |
|---|---|
| `Dockerfile` | alpine + openssh-client + sshpass + haproxy |
| `entrypoint.sh` | parse tunnels.txt, spawn ssh -D children, exec haproxy |
| `docker-compose.yml` | service definition |
| `tunnels.txt` | tunnel list (secrets, not for commit) |
| `tunnels.example.txt` | sample tunnel list |
| `.env` | local runtime config (git-ignored) |
| `.env.example` | sample runtime config (`LOAD_BALANCE`, `FORCE_IPV4`) |
| `scripts/validate_tunnels.py` | format + liveness checker |
| `scripts/generate_haproxy.cfg.py` | optional haproxy config generator |
| `.github/workflows/ci.yml` | CI: validate example config + build image |
| `LICENSE` | MIT |

## Hardening (optional)

- Force IPv4 exits: set `FORCE_IPV4=1` (env) — every tunnel then uses `ssh -4`.
- Quiet logs: ssh runs with `-q -o LogLevel=ERROR` (no MOTD banners); haproxy runs with `-q`.
- Use key auth instead of password: replace `sshpass ... ssh -p` with `ssh -i`, and move credentials out of `tunnels.txt`.

## Security notes

- Container: `USER nobody`, `cap_drop: ALL`, `read_only: true`, `no-new-privileges`, `tmpfs /tmp`.
- Only `127.0.0.1` is exposed. Do not change `ports:` to `0.0.0.0`.
- `tunnels.txt` holds plaintext passwords — `chmod 600`, never commit.
- SSH host keys are trusted on first use (`accept-new`), stored in tmpfs.
- Exit IPs are datacenter IPs — sites with strict IP reputation may still block.
- Password rotation: edit `tunnels.txt` then recreate the service; the tunnel auto-respawns on failure.

## License

MIT (add a `LICENSE` file before publishing).
