# maruta

<p align="center">
  <img src="assets/maruta-512×512.png" alt="maruta logo" width="256">
</p>

<p align="center">
  <img src="https://img.shields.io/badge/License-MIT-yellow.svg?style=for-the-badge" alt="License MIT">
  <img src="https://img.shields.io/badge/docker-%230db7ed.svg?style=for-the-badge&logo=docker&logoColor=white" alt="Docker">
  <img src="https://img.shields.io/badge/alpine_linux-%230D597F.svg?style=for-the-badge&logo=alpine-linux&logoColor=white" alt="Alpine Linux">
  <img src="https://img.shields.io/badge/python-3670A0?style=for-the-badge&logo=python&logoColor=ffdd54" alt="Python">
  <img src="https://img.shields.io/badge/github-%23121011.svg?style=for-the-badge&logo=github&logoColor=white" alt="GitHub">
  <img src="https://img.shields.io/badge/ghcr.io-maruta-blue?style=for-the-badge&logo=github&logoColor=white" alt="GHCR">
</p>

Local SOCKS5 proxy: many SSH tunnels, one `ip:port` endpoint. Round-robin or failover balancing, auto-respawn, health-checked.

Logo assets: `assets/maruta-16×16.png` (favicon), `assets/maruta-32×32.png` (toolbar icon), `assets/maruta-512×512.png` (README), `assets/maruta-1024×1024.png` (master).

## What it does
- Reads `tunnels.txt` (one `HOST PORT USER PASS` per line).
- Opens one SSH dynamic forward (`ssh -D`) per line on `127.0.0.1:1081+i`.
- haproxy (tcp mode) load-balances them on `:1080`, published as `127.0.0.1:18080`.
- Balancing mode selectable via `.env`: `roundrobin` (default) or `failover`.
- Dead tunnels are skipped automatically (health check every 2s, `fall 2 rise 1`).
- Optional `FORCE_IPV4=1` forces every tunnel to use `ssh -4` (IPv4 only).

```mermaid
flowchart LR
  C[client] -->|socks5| P["127.0.0.1:18080"] --> H["haproxy :1080"] --> T1["127.0.0.1:1081 ssh-D host1"]
  H --> T2["127.0.0.1:1082 ssh-D host2"]
  H --> T3["127.0.0.1:1083 ssh-D host3"]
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

Rotate exit IP: run `curl` multiple times — round-robin cycles through tunnels.

## Prebuilt image (GHCR)
Every push to `main` publishes an image to GitHub Container Registry:
`ghcr.io/abewisnu/maruta:latest` (plus `:<full-sha>`).

```sh
docker pull ghcr.io/abewisnu/maruta:latest
```
To run from the published image instead of building locally, replace `build: .` in `docker-compose.yml` with:
```yaml
image: ghcr.io/abewisnu/maruta:latest
```
First publish: make the package public in the repo → Packages → `maruta` → Package settings → Change visibility.

## Connect it to a client / proxy pool
Any SOCKS5 client or proxy pool can use the single endpoint:
`socks5://127.0.0.1:18080`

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
- `scripts/validate_tunnels.py` – validate `tunnels.txt` format, optionally live check with `--live`.
- `scripts/generate_haproxy.cfg.py` – optional generator of a standalone `haproxy.cfg` from `tunnels.txt`; the entrypoint generates its own config at startup.

Example:
```sh
python3 scripts/validate_tunnels.py tunnels.example.txt
python3 scripts/validate_tunnels.py tunnels.txt --live
```

## Config / files
- `Dockerfile` – alpine:3.20 base, installs openssh-client sshpass ca-certificates haproxy; copies `entrypoint.sh`; ENTRYPOINT `/entrypoint.sh`. `tunnels.txt` is **mounted at runtime** (`./tunnels.txt:/config/tunnels.txt:ro`), never baked into the image.
- `entrypoint.sh` – parses `tunnels.txt`, spawns `ssh -D` children, runs generated `haproxy` config with traffic logs piped to container stdout.
- `docker-compose.yml` – service `tunnel-lb` (port `127.0.0.1:18080→1080/tcp`, read_only, cap_drop ALL, no-new-privileges, tmpfs /tmp).
- `tunnels.txt` – tunnel list (secrets, **not** for commit).
- `tunnels.example.txt` – sample tunnel list.
- `.env` – local runtime config (git-ignored).
- `.env.example` – sample runtime config (`LOAD_BALANCE`, `FORCE_IPV4`); git-ignored.
- `scripts/validate_tunnels.py`, `scripts/generate_haproxy.cfg.py` – Python helpers.
- `.github/workflows/ci.yml` – CI: validate example config + build image.
- `LICENSE` – MIT (ABE WISNU 2026).

## Hardening (optional)
- Force IPv4 exits: set `FORCE_IPV4=1` (env) — every tunnel then uses `ssh -4`.
- Quiet logs: ssh runs with `-q -o LogLevel=ERROR` (no MOTD banners); haproxy runs with `-q`.
- Key auth instead of password: replace `sshpass ... ssh -p` with `ssh -i`, move credentials out of `tunnels.txt`.

## Security notes
- Container: `USER` unset in Dockerfile, runs minimal; `cap_drop: ALL`, `read_only: true`, `no-new-privileges`, `tmpfs /tmp`.
- Only `127.0.0.1` exposed. Do not change `ports:` to `0.0.0.0`.
- `tunnels.txt` holds plaintext passwords — `chmod 600`, never commit.
- SSH host keys trusted on first use (`accept-new`), stored in tmpfs.
- Exit IPs are datacenter IPs — sites may still block.
- Password rotation: edit `tunnels.txt` then recreate the service; tunnel auto-respawns on failure.

## License
MIT (ABE WISNU 2026).
