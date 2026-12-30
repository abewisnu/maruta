# Contributing to maruta

Thanks for your interest in improving maruta! 🌬️

## Ways to help

- 🐛 Report bugs — open an issue with: what you did, what happened, what you expected, and `docker compose logs tunnel-lb` output (redact credentials).
- 💡 Suggest features — open an issue describing the use case first, before writing code.
- 🔧 Pull requests — bug fixes and small improvements are welcome.

## Ground rules

1. **Never commit real credentials.** `tunnels.txt` and `.env` are git-ignored — keep it that way. Use `tunnels.example.txt` for samples.
2. Shell code must pass `sh -n` (POSIX `sh`, not bash) and, when available, `shellcheck`.
3. Python code must pass `python3 -m py_compile`.
4. Keep the image minimal: the Dockerfile installs only what the runtime needs.
5. Document user-facing changes in `README.md` and `CHANGELOG.md`.

## Development workflow

```sh
git clone https://github.com/abewisnu/maruta.git
cd maruta

cp tunnels.example.txt tunnels.txt   # add your own test tunnels
chmod 600 tunnels.txt
cp .env.example .env

docker compose up -d --build
curl -s --max-time 15 -x socks5h://127.0.0.1:18080 https://ifconfig.me
```

Before opening a PR:

```sh
sh -n entrypoint.sh
python3 -m py_compile scripts/*.py
python3 scripts/validate_tunnels.py tunnels.example.txt
docker compose build
```

CI runs the same checks plus a Trivy image scan on every push.

## Commit style

Conventional Commits, e.g. `feat:`, `fix:`, `docs:`, `ci:`. Keep the subject line short.
