# Changelog

All notable changes to this project are documented in this file.
Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versioning follows [SemVer](https://semver.org/).

## [0.6.0] - 2026-12-31

### Added
- `LOAD_BALANCE=leastconn|lc` — new connections go to the tunnel with the fewest active sessions.
- `LOAD_BALANCE=source|sticky` — sticky sessions via haproxy `balance source`; same client IP keeps one tunnel, remapped if it dies.
- Optional haproxy web stats page (`STATS=1`, `STATS_PORT` internal, `STATS_HOST_PORT` loopback-only host port) plus documented raw `show stat` access through the stats socket.

### Changed
- `docker-compose.yml` now publishes the stats port (refused by default via `STATS=0`).
- `.env.example` documents `STATS` / `STATS_PORT` / `STATS_HOST_PORT`.

### Docs
- README: balancing modes table, stats page + socket usage.
- `docs/configuration.html`, `docs/how-it-works.html`, `docs/troubleshooting.html`, `docs/index.html`, `docs/quickstart.html` updated; footer version bumped to 0.6.0.

## [0.5.0] - 2026-12-31

### Fixed
- Healthcheck: `/healthcheck.sh` is healthy only when haproxy listens **and** at least one backend is `UP` (reads the haproxy stats socket; `socat` added to image). All-tunnels-down now reports `unhealthy`.
- Haproxy idle timeout raised to 600s and made configurable via `IDLE_TIMEOUT`.
- SSH tunnel errors no longer silenced (`-q` removed from `ssh`).
- `known_hosts` stored per tunnel host (`<host>.kh`) instead of per slot index — reordering `tunnels.txt` no longer mixes host keys.
- Duplicate `host:user` lines skipped at runtime and reported by `scripts/validate_tunnels.py`.
- Single-file bind mount caveat documented; reload via `docker kill -s HUP` documented.
- GitHub Actions pinned to commit SHAs in all workflows; publish workflow serialized with `concurrency:`.
- `release.yml` extracts the matching CHANGELOG section into the release body.

### Added
- Trivy scans **both** `linux/amd64` and `linux/arm64` images before pushing to GHCR.
- CI e2e covers failover, duplicate config, invalid config (non-zero exit), `FORCE_IPV4=1`; images pinned by digest; `timeout-minutes` on all jobs.
- `docker-compose.yml`: `init: true`, `pids_limit: 256`, `IDLE_TIMEOUT` env passthrough.

### Changed
- `.dockerignore` allows `healthcheck.sh` into build context.

## [0.4.1] - 2026-12-31
### Fixed
- `entrypoint.sh`: `cleanup()` no longer exits early under `set -eu` when reaping haproxy (`wait` now tolerates non-zero exit).

### Added
- CI: end-to-end smoke test — two throwaway `sshd` backends + round-robin assertion through the single SOCKS5 endpoint.
- `release.yml`: GitHub Release auto-created from `v*` tags with generated release notes.

## [0.4.0] - 2026-12-30

### Changed
- CI now Trivy-scans the image **before** pushing to GHCR (amd64 scan artifact) instead of after publishing.
- `entrypoint.sh`: `set -u` for unset-variable safety; SIGTERM to a tunnel loop now kills the running `ssh` child directly.
- Logo assets renamed to ASCII filenames (`maruta-512.png`, etc.).

## [0.3.0] - 2026-12-30

### Changed
- Base image bumped `alpine:3.23` → `alpine:3.25` (dependabot #1).
- `entrypoint.sh`: extra-field warning now reports the actual file line number.

## [0.2.0] - 2026-12-30

### Changed
- `docker-publish.yml` now also triggers on `v*` tags and builds multi-arch (`linux/amd64`, `linux/arm64`).
- GHCR publish pipeline now Trivy-scans the published image by digest before the job exits.
- `entrypoint.sh`: warns on lines with more than 4 fields; SIGTERM now also stops tunnel and rotator subshells.

## [0.1.0] - 2026-12-30

### Added
- One `ssh -D` tunnel per line of `tunnels.txt`, balanced by haproxy on a single SOCKS5 endpoint.
- `LOAD_BALANCE` config: `roundrobin` (default) or `failover` (primary + hot standby).
- `FORCE_IPV4=1` → every tunnel dials with `ssh -4`.
- Health checks (`inter 2s fall 2 rise 1`), `option redispatch`, `retry-on conn-failure`.
- Auto-respawn with exponential backoff (3s → 60s cap); backoff resets after 30s of uptime.
- Structured container logs: tunnel lifecycle, haproxy UP/DOWN, one line per connection; log file bounded at 2 MiB.
- Graceful shutdown: SIGTERM forwarded to haproxy.
- Non-root container user `maruta`; `known_hosts` persisted in a named volume.
- `scripts/validate_tunnels.py` (format + `--live` auth check) and `scripts/generate_haproxy.cfg.py` (standalone config, mirrors runtime).
- CI: config validation + image build (GHCR publish, Trivy scan).
- Compose healthcheck (`nc -z 127.0.0.1 1080`) and bounded Docker log rotation.

### Security
- `tunnels.txt` mounted read-only at runtime, never baked into the image.
- Passwords passed via `SSHPASS` env (`sshpass -e`), not visible on the command line.
- Container hardening: `cap_drop: ALL`, `read_only: true`, `no-new-privileges`, tmpfs `/tmp`.
