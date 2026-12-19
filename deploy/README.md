# Server deployment

## What runs where

- n8n 2.42.3 runs in Docker on a small cloud server (`docker-compose.server.yml`).
- `ask-bot` runs next to it. It asks Telegram for new messages (long polling), so it needs no open port. It reaches n8n inside the Docker network.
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
- `TELEGRAM_BOT_TOKEN`, `ALLOWED_USER_ID`, `ASK_SECRET` – for the ask-bot (see `.env.example`)

## Start and update

```
docker compose -f docker-compose.server.yml up -d --build
```

- The compose file builds the bot from `../ask-bot`, so keep the same folders as in this repository.
- Run it from the same folder as before. Docker names the data volume after the folder, so another folder starts with an empty n8n.

- Pin `N8N_VERSION` to an exact version. To update: change it, then run `docker compose -f docker-compose.server.yml pull` and `up -d` again.
- Never use `docker compose down -v`. It erases the data volume (workflows, credentials, history).

## Add the ask-bot to a running server

1. Back up first (see Backup).
2. Copy the `ask-bot/` folder and the new `docker-compose.server.yml` to the server and add the three ask-bot values to `.env`.
3. In n8n, create a **Header Auth** credential: name `X-Ask-Secret`, value = `ASK_SECRET`.
4. Import `workflows/techpulse-ask.json`, select the Header Auth and OpenAI credentials, set the Error workflow, and publish it. The Production URL in the Webhook node must end with `/webhook/techpulse-ask`.
5. Start with the command above, then check `docker logs ai-techpulse-ask-bot`.
6. Send the bot a link.

If it does not work, look at `docker logs ai-techpulse-ask-bot`:

| Log | Meaning |
|---|---|
| `n8n answered 403` | `ASK_SECRET` and the n8n credential are different |
| `n8n answered 404` | The workflow is not published, or the webhook path is different |
| `n8n answered 500` | The workflow failed: see its executions in n8n |
| `n8n not reachable` | n8n is down, or took too long to answer |
| `could not send to Telegram, next try` | Connection problem; the bot tries 6 times in about 30 seconds |
| `could not answer a message` | All tries failed: send the link again |
| `Conflict` | Another program receives messages with the same bot token |
| `Telegram rejected TELEGRAM_BOT_TOKEN` | Wrong token in `.env` |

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
3. Create the credentials: Telegram, OpenAI, GitHub, Google service account, Header Auth (`X-Ask-Secret`).
4. Import `workflows/*.json`.
5. Replace `YOUR_CHAT_ID` and `YOUR_SHEET_ID` in the imported nodes.
6. In each workflow's settings, set the Error workflow. In the daily digest, select `techpulse-security` again in the `Security Workflow` node (ids change on import).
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
