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

## Updating the workflows in this repo

1. Export from the running n8n (see Backup above) and copy the folder to your computer.
2. Remove ids and secrets: `python scripts/sanitize_workflows.py <EXPORT_DIR> <CLEAN_DIR>`.
3. Copy the files from `<CLEAN_DIR>` into `workflows/` and review the diff.
4. Enable the commit check once per clone: `git config core.hooksPath .githooks`. Every `git commit` then runs `python scripts/sanitize_workflows.py --check workflows` and blocks the commit if a secret or a real id is left.

What to look for in the diff:

- Only the changes you expect (nodes, prompts, connections). No unrelated noise.
- `YOUR_CHAT_ID` and `YOUR_SHEET_ID` are still placeholders. No real chat ids, sheet ids, tokens, keys or emails.
- `"active": false` is still set, and credentials appear by name only.

## Security notes

- Open no ports except SSH.
- Use SSH key login; disable password login.
- No secrets in git: no `.env`, tokens, keys, real chat IDs or sheet IDs.
