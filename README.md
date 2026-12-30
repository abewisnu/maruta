# maruta

Local SOCKS5 proxy: many SSH tunnels, one `ip:port` endpoint. Round-robin, auto-respawn, health-checked.

## What it does

- Reads `tunnels.txt` (one `HOST PORT USER PASS` per line).
- Opens one SSH dynamic forward (`ssh -D`) per line on `127.0.0.1:1081+i`.
- haproxy (tcp mode) load-balances them on `:1080`, published as `127.0.0.1:18080`.
- Dead tunnels are skipped automatically (health check every 5s).

```
client ──socks5──> 127.0.0.1:18080 ──> haproxy :1080 ──> 127.0.0.1:1081 (ssh-D host1)
                                                       ├─> 127.0.0.1:1082 (ssh-D host2)
                                                       └─> 127.0.0.1:1083 (ssh-D host3)
```

## Usage

```sh
# 1. edit tunnels.txt
#    host port user pass   (one per line)

# 2. build & run
docker compose up -d --build

# 3. verify
curl -s --max-time 15 -x socks5h://127.0.0.1:18080 https://ifconfig.me
```

Rotate exit IP: run curl multiple times — round-robin cycles through tunnels.

## 9Router / proxy pool integration

Import one line into your proxy pool:

```
socks5://127.0.0.1:18080
```

If the proxy consumer runs inside Docker, use `socks5://host.docker.internal:18080`
(on Linux add `extra_hosts: ["host.docker.internal:host-gateway"]`).

## Adding / removing tunnels

Edit `tunnels.txt`, then:

```sh
docker compose up -d --build --force-recreate tunnel-lb
```

The entrypoint reads `tunnels.txt` only at startup.

## Security notes

- Container: `USER nobody`, `cap_drop: ALL`, `read_only: true`, `no-new-privileges`, `tmpfs /tmp`.
- Only `127.0.0.1` is exposed. Do not change `ports:` to `0.0.0.0`.
- `tunnels.txt` holds plaintext passwords — `chmod 600`, never commit.
- SSH host keys are trusted on first use (`accept-new`), stored in tmpfs.
- Exit IPs are datacenter IPs — sites with strict IP reputation may still block.

## Files

| File | Purpose |
|---|---|
| `Dockerfile` | alpine + openssh-client + sshpass + haproxy |
| `entrypoint.sh` | parse tunnels.txt, spawn ssh -D children, exec haproxy |
| `docker-compose.yml` | service definition |
| `tunnels.txt` | tunnel list (secrets, not for commit) |
