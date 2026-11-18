# Server deployment

## What runs where

- n8n 2.42.3 runs in Docker on a small cloud server (`docker-compose.server.yml`).
- Port 5678 is bound to `127.0.0.1` only. Nothing is exposed to the internet.
- Open the editor from your PC through an SSH tunnel, then browse to `http://localhost:5679`:

```
ssh -N -L 5679:127.0.0.1:5678 ubuntu@<SERVER_IP>
```

## .env variables (names only)

Create `.env` next to the compose file on the server. Never commit it.

- `N8N_VERSION` – pinned image tag, e.g. `2.42.3`
- `GENERIC_TIMEZONE`
- `N8N_ENCRYPTION_KEY`

## Start and update

```
docker compose -f docker-compose.server.yml up -d
```

- Pin `N8N_VERSION` to an exact version. To update: change it, then run `docker compose -f docker-compose.server.yml pull` and `up -d` again.
- Never use `docker compose down -v`. It erases the data volume (workflows, credentials, history).

## Backup

- With the default SQLite database, stop n8n before copying the data volume (`docker compose stop`), copy, then start it again.
- Export with the n8n CLI (inside the container):
  - `n8n export:workflow --backup --output=<DIR>/workflows/`
  - `n8n export:credentials --backup --output=<DIR>/credentials/`
- These exports contain workflows and credentials only. They do NOT include users, executions, variables or the encryption key.
- Keep `N8N_ENCRYPTION_KEY` in a password manager. Without it, exported credentials and the volume's credentials cannot be decrypted.

## Restore checklist

1. Start n8n (`up -d`) and open the editor through the SSH tunnel.
2. Create the owner account.
3. Create the credentials: Telegram, OpenAI, GitHub, Google service account.
4. Import `workflows/*.json`.
5. Replace `YOUR_CHAT_ID` and `YOUR_SHEET_ID` in the imported nodes.
6. In each workflow's settings, set the Error workflow.
7. Publish (activate) the workflows.

## Sync script

`scripts/sync_workflows.ps1` pulls the current workflows from the server into this repo, sanitized.

What it does:

1. Checks the setup (repo root, python, ssh/scp, the `techpulse` SSH alias, `_incoming/` is git-ignored).
2. Over one SSH call, runs `n8n export:workflow --backup` inside the container and copies the result to a new folder under `~/backups` on the server. It only reads; it never changes or deletes workflows or credentials on the server. It keeps only the newest 10 `workflows-*` backup folders (server and PC) and removes older ones.
3. Downloads that folder to `%USERPROFILE%\Documents\techpulse-backups\` (real ids, stays outside git).
4. Sanitizes into `_incoming\clean`, then copies every workflow into `workflows/`. Workflows named `tmp-...` are skipped.

Commit check: run once per clone `git config core.hooksPath .githooks`. After that, every `git commit` runs `python scripts/sanitize_workflows.py --check workflows` and blocks the commit if a secret or real id is found.

Run it from the repo root (it asks for your SSH passphrase):

```
powershell -ExecutionPolicy Bypass -File scripts\sync_workflows.ps1
```

The script never runs `git add`, `commit` or `push`. Review in VS Code → Source Control, then stage, commit and push yourself.

What to look for in the diff:

- Only the changes you expect (nodes, prompts, connections). No unrelated noise.
- `YOUR_CHAT_ID` and `YOUR_SHEET_ID` are still placeholders. No real chat ids, sheet ids, tokens, keys or emails.
- `"active": false` is still set, and credentials appear by name only.

## Security notes

- Open no ports except SSH.
- Use SSH key login; disable password login.
- No secrets in git: no `.env`, tokens, keys, real chat IDs or sheet IDs.
