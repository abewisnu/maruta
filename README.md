# maruta

<p align="center">
  <img src="assets/maruta-512.png" alt="maruta logo" width="256">
</p>

<p align="center">
  <img src="https://img.shields.io/badge/License-MIT-yellow.svg?style=for-the-badge" alt="License MIT">
  <img src="https://img.shields.io/badge/docker-%230db7ed.svg?style=for-the-badge&logo=docker&logoColor=white" alt="Docker">
  <img src="https://img.shields.io/badge/alpine_linux-%230D597F.svg?style=for-the-badge&logo=alpine-linux&logoColor=white" alt="Alpine Linux">
  <img src="https://img.shields.io/badge/python-3670A0?style=for-the-badge&logo=python&logoColor=ffdd54" alt="Python">
  <img src="https://img.shields.io/badge/github-%23121011.svg?style=for-the-badge&logo=github&logoColor=white" alt="GitHub">
  <img src="https://img.shields.io/badge/ghcr.io-maruta-blue?style=for-the-badge&logo=github&logoColor=white" alt="GHCR">
  <img src="https://github.com/abewisnu/maruta/actions/workflows/ci.yml/badge.svg" alt="CI">
  <a href="https://doi.org/10.5281/zenodo.25848785"><img src="https://zenodo.org/badge/DOI/10.5281/zenodo.25848785.svg" alt="DOI"></a>
  <span>Paper: CC BY 4.0 · Code: MIT</span>
</p>


<p align="center">
  <strong>One local SOCKS5 endpoint in front of many SSH tunnels.</strong><br>
  Round-robin or failover balancing · health checks · auto-respawn · Docker-ready.
</p>

<p align="center">
  <img src="docs/assets/topology.gif" alt="Animation: clients connect to haproxy :1080, which balances traffic across SSH tunnels t0-t3 to remote hosts; t2 goes down and traffic skips it automatically" width="1520">
</p>

---

## ✨ What it does

- 📝 Reads `tunnels.txt` — one `HOST PORT USER PASS` per line (space-separated; passwords cannot contain spaces).
- 🔐 Opens one SSH dynamic forward (`ssh -D`) per line on `127.0.0.1:1081+i`.
- ⚖️ haproxy (tcp mode) balances them on `:1080`, published as `127.0.0.1:18080`.
- 🔁 Balancing mode selectable via `.env`: `roundrobin` (default), `failover`, `leastconn`, or `source` (sticky per client IP).
- 📊 Optional haproxy stats page via `STATS=1` (`http://127.0.0.1:18081/`), plus raw stats from the admin socket.
- ❤️ Dead tunnels are skipped automatically (health check every 2s, `fall 2 rise 1`).
- 🛰️ `FORCE_IPV4=1` forces every tunnel to use `ssh -4` (IPv4 only).
- 📜 Structured logs in `docker logs`: tunnel lifecycle, health events, every connection.

```mermaid
flowchart LR
  C[client] -->|socks5| P["127.0.0.1:18080"] --> H["haproxy :1080"] --> T1["127.0.0.1:1081 ssh-D host1"]
  H --> T2["127.0.0.1:1082 ssh-D host2"]
  H --> T3["127.0.0.1:1083 ssh-D host3"]
```

## 🚀 Quick Start

**Requirements:** Docker with Compose v2 (`docker compose version`), and SSH accounts that allow password login (`sshpass`).

```sh
# 1️⃣ Clone
git clone https://github.com/abewisnu/maruta.git
cd maruta

# 2️⃣ Add tunnel credentials (one per line: HOST PORT USER PASS)
cp tunnels.example.txt tunnels.txt
chmod 600 tunnels.txt
$EDITOR tunnels.txt

# 3️⃣ Optional: runtime config
cp .env.example .env

# 4️⃣ Build & start
docker compose up -d --build

# 5️⃣ Verify — prints your exit IP
curl -s --max-time 15 -x socks5h://127.0.0.1:18080 https://ifconfig.me
```

Run the check a few times — in `roundrobin` mode the exit IP rotates across tunnels. ✅

## 🧭 Usage

### Rotate exit IP
```sh
for i in 1 2 3; do curl -s -x socks5h://127.0.0.1:18080 https://ifconfig.me; echo; done
```

### Connect clients
Any SOCKS5 client can use the single endpoint:

```
socks5://127.0.0.1:18080
```

| Client | Setting |
|---|---|
| `curl` | `curl -x socks5h://127.0.0.1:18080 https://example.com` |
| `environment` | `ALL_PROXY=socks5h://127.0.0.1:18080` |
| Docker container | `socks5://host.docker.internal:18080` — on Linux add `extra_hosts: ["host.docker.internal:host-gateway"]` |

### Watch logs
```sh
docker compose logs -f tunnel-lb
```
Shows tunnel start/close events, haproxy UP/DOWN health checks, and one line per connection:

```
2026-12-30T13:31:12+0000 [maruta] tunnel t0 starting: user@host:22 -> 127.0.0.1:1081
Server tunnels/t1 is UP, reason: Layer4 check passed ...
192.168.148.1:56340 [30/Dec/2026:13:31:12.002] socks_in tunnels/t1 1/0/2183 5080 -- 2/2/1/0/0 0/0
```

## ⚙️ Configuration (`.env`)

```sh
cp .env.example .env
```

| Variable | Default | Purpose |
|---|---|---|
| `LOAD_BALANCE` | `roundrobin` | `roundrobin` = each request cycles through tunnels; `failover` = first tunnel is primary, others hot standby; `leastconn` = new connections go to the tunnel with the fewest active sessions; `source` = sticky, same client IP always uses the same tunnel |
| `FORCE_IPV4` | `0` | `1` = every tunnel uses `ssh -4` (IPv4 only) |
| `IDLE_TIMEOUT` | `600` | Haproxy client/server idle timeout in seconds; idle SOCKS5 connections are closed after this long |
| `STATS` | `0` | `1` = enable haproxy web stats page on `STATS_PORT` (published only to `127.0.0.1`, no auth) |
| `STATS_PORT` | `8404` | Container-internal stats port (used when `STATS=1`) |
| `STATS_HOST_PORT` | `18081` | Host-side port for the stats page (bound to `127.0.0.1` only) |

All four balancing modes are opt-in through `.env`; the default stays `roundrobin`.

### Balancing modes at a glance

| Mode | Best for | Trade-off |
|---|---|---|
| `roundrobin` | even spread of new connections, rotate exit IP | each request may exit from a different IP |
| `failover` | one primary exit, hot standby | standbys carry no traffic |
| `leastconn` | mixed connection lifetimes (long downloads + short calls) | no strict rotation |
| `source` | sites that break when IP changes mid-session | heavier clients stick to one tunnel |

### Stats page and socket

```sh
# .env
STATS=1
# then recreate: docker compose up -d --force-recreate tunnel-lb
open http://127.0.0.1:18081/
```

Raw CSV (works even with `STATS=0`):

```sh
docker exec tunnel-lb sh -c 'printf "show stat\n" | socat - UNIX-CONNECT:/tmp/haproxy.sock'
```

Apply changes:
```sh
docker compose up -d --force-recreate tunnel-lb
```

> 💡 **Failover** switches new connections to a standby tunnel when the primary dies; connections already open are TCP-bound and drop (haproxy immediately retries failed handshakes via `option redispatch` + `retry-on conn-failure`).

## 🧩 Managing tunnels

Add, edit, or remove lines in `tunnels.txt`, then reload:

```sh
docker compose up -d --force-recreate tunnel-lb
# or, for a quick reload with the same image:
docker kill -s HUP tunnel-lb   # clean exit; restart policy brings it back with the new config
```

`tunnels.txt` is read only at container start, so a restart is required. Duplicate `host:user` lines are skipped with a `skip duplicate tunnel` warning (first entry wins).

> ⚠️ `tunnels.txt` is bind-mounted as a single file. Editors that save via atomic replace (rename) leave the container reading the old inode — use `docker compose up -d --force-recreate` (or the HUP reload above) after editing to be safe.

## 🐳 Prebuilt image (GHCR)

Every push to `main` publishes `ghcr.io/abewisnu/maruta:latest` and `:<full-sha>`; every `v*` tag publishes `:vX.Y.Z` (e.g. `ghcr.io/abewisnu/maruta:v0.1.0`). Images are built multi-arch (`linux/amd64`, `linux/arm64`) and Trivy-scanned for CRITICAL/HIGH before the publish completes.

```sh
docker pull ghcr.io/abewisnu/maruta:latest
```

Prefer the published image? Replace `build: .` in `docker-compose.yml` with:

```yaml
image: ghcr.io/abewisnu/maruta:latest
```

> 🔓 First publish is private — make it public in repo → **Packages** → `maruta` → **Package settings** → **Change visibility**.

## 🛠️ Scripts

```sh
# validate format only
python3 scripts/validate_tunnels.py tunnels.txt

# validate format + live reachability/auth check
python3 scripts/validate_tunnels.py tunnels.txt --live

# optional: standalone haproxy.cfg generator
python3 scripts/generate_haproxy.cfg.py tunnels.txt haproxy.cfg
```

## 📁 Project structure

```
maruta/
├── assets/                 # logos (16, 32, 512, 1024 px)
├── scripts/                # validate_tunnels.py, generate_haproxy.cfg.py
├── .github/workflows/      # ci.yml (validate + build), docker-publish.yml (GHCR)
├── Dockerfile              # alpine:3.25 + openssh-client + sshpass + haproxy
├── docker-compose.yml      # service tunnel-lb, mounts tunnels.txt read-only
├── entrypoint.sh           # spawns ssh -D loops, generates & runs haproxy
├── tunnels.example.txt     # sample tunnel list
├── .env.example            # LOAD_BALANCE, FORCE_IPV4
├── tunnels.txt             # real credentials — git-ignored, chmod 600
├── .env                    # local config — git-ignored
├── CHANGELOG.md            # version history
├── CONTRIBUTING.md         # how to contribute
├── SECURITY.md             # vulnerability reporting
├── .dockerignore           # minimal build context
├── LICENSE                 # MIT
└── README.md
```

Tunnel respawn uses exponential backoff (3s → 60s cap) and resets after 30s of healthy uptime. The container healthcheck (`/healthcheck.sh`) is only `healthy` when haproxy listens **and** at least one tunnel backend is `UP` (queried over the haproxy stats socket) — a container with all tunnels down shows `unhealthy`.

## 🩺 Troubleshooting

| Symptom | Fix |
|---|---|
| `No tunnels configured` | `tunnels.txt` is empty or malformed — each line needs 4 fields: `HOST PORT USER PASS` |
| `docker logs` shows no traffic | Set `LOAD_BALANCE=roundrobin`, recreate container, run `docker compose logs -f tunnel-lb` |
| `FORCE_IPV4=1` but exit IP still IPv6 | `ssh -4` only forces the tunnel connection over IPv4; the remote host may still egress IPv6 |
| Tunnel alive but requests hang | Health check is Layer4 (ssh -D listener). A stuck upstream shows as UP until SSH keepalive (15s ×2) drops it |
| Tunnel loops `closed, respawn in 3s` | Run `python3 scripts/validate_tunnels.py tunnels.txt --live` — check host/port/user/pass |
| Sites reject connection | Exit IP may be IPv6 — set `FORCE_IPV4=1`, recreate |
| `host.docker.internal` unresolved (Linux) | Add `extra_hosts: ["host.docker.internal:host-gateway"]` to consuming container |
| `.env` change ignored | Must run `docker compose up -d --force-recreate tunnel-lb` |

## 🔒 Security notes

- `tunnels.txt` holds plaintext SSH passwords — `chmod 600`, never commit (git-ignored).
- `tunnels.txt` is **not baked into the image**; it is mounted at runtime (`./tunnels.txt:/config/tunnels.txt:ro`).
- Container hardening: `cap_drop: ALL`, `read_only: true`, `no-new-privileges`, `tmpfs /tmp`.
- Published only on `127.0.0.1:18080` — do not change `ports:` to `0.0.0.0`.
- SSH host keys trusted on first use (`accept-new`), persisted in the `known_hosts` named volume — a changed key is rejected.
- Passwords passed through `SSHPASS` env (`sshpass -e`) instead of the command line.
- Container runs as non-root user `maruta`.
- Password rotation: edit `tunnels.txt` → `docker compose up -d --force-recreate tunnel-lb`.

## 📄 License

MIT — see [`LICENSE`](LICENSE).

## 📚 Citation

A working paper describing maruta is published on Zenodo:

- DOI: [`10.5281/zenodo.25848785`](https://doi.org/10.5281/zenodo.25848785)
- Record: [zenodo.org/records/25848785](https://zenodo.org/records/25848785)

Paper license: CC BY 4.0 · Code license: MIT
