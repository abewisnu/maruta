# Security Policy

## Supported versions

Only the latest release on `main` receives security fixes.

## Design assumptions

- maruta is meant to run on a **trusted host** and publish only on `127.0.0.1`.
- `tunnels.txt` contains plaintext SSH passwords. Protect it with `chmod 600` and filesystem access controls.
- SSH host keys are accepted on first use (`accept-new`) and stored in a named volume (`known_hosts`); a **changed** key is rejected.

## Reporting a vulnerability

Please report privately: use [GitHub security advisories](https://github.com/abewisnu/maruta/security/advisories/new)
("Report a vulnerability"). Do not open a public issue for vulnerabilities.

Include: description, impact, reproduction steps, and affected version/commit.

## Hardening checklist for deployments

- Keep `ports:` bound to `127.0.0.1` (default). Never publish to `0.0.0.0` without your own auth layer.
- Prefer SSH keys over passwords when your provider allows it.
- Rotate tunnel credentials regularly; recreate the container after editing `tunnels.txt`.
- Run with the provided compose hardening (`cap_drop: ALL`, `read_only: true`, `no-new-privileges`).
