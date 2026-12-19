# AI News Digest (n8n)

[![Checks](https://github.com/JunHao711/ai-news-digest-n8n/actions/workflows/checks.yml/badge.svg)](https://github.com/JunHao711/ai-news-digest-n8n/actions/workflows/checks.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)
![n8n](https://img.shields.io/badge/built%20with-n8n-ea4b71)

A self-hosted [n8n](https://n8n.io) automation that collects AI and IT news every day, lets an AI agent decide what really matters, and sends one short digest to Telegram.

## Why

AI and IT news changes fast. Checking many sites by hand is slow, and I miss important items. This project filters the noise and keeps the signal.

## Features

- **Many sources in one place.** Hacker News, OpenAI, Hugging Face (blog and daily papers), AWS ML Blog, Google DeepMind, Mistral and GitHub search.
- **AI scores every item from 1 to 10.** The agent returns structured output, so the next steps can sort and filter by score.
- **Deeper explanation for the top items.** The best items are fetched and explained by a second agent.
- **One grouped digest on Telegram**, sent every day.
- **History log in Google Sheets**, used to avoid repeating items.
- **Ask for a summary.** Paste a link to the bot and it reads the page and answers with a short Chinese summary.
- **Weekly report with content ideas**, checked by a "judge" agent.
- **Security news workflow** (The Hacker News, SecurityWeek, CVE feed) and an **error alert** workflow.

## Workflows

| File | What it does |
|---|---|
| `techpulse-basic.json` | The first version: Hacker News top stories, AI summary, Telegram |
| `techpulse-intermediate.json` | The daily digest: many sources, scoring, history log, grouped message |
| `techpulse-advanced_v1.json` | A work-in-progress version of the daily digest |
| `techpulse-weekly.json` | Weekly report built from the history log, with content ideas and a judge agent |
| `techpulse-security.json` | Collects and explains security news (called by the daily digest) |
| `techpulse-ask.json` | Reads one web page and returns a summary (called by `ask-bot/`) |
| `techpulse-error-alert.json` | Sends a Telegram message when another workflow fails |

## How it works

```mermaid
flowchart LR
    S["Sources<br/>Hacker News, RSS feeds,<br/>GitHub, HF papers"] --> N["Normalize and merge"]
    N --> A["AI agent<br/>score 1-10"]
    A --> E["AI agent<br/>explain top items"]
    E --> T["Telegram digest"]
    E --> L[("Google Sheet<br/>history log")]
    L --> W["Weekly report<br/>and idea judge"]
    W --> T
```

## Tech

n8n (self-hosted with Docker), OpenAI API, Telegram Bot API, Google Sheets API, GitHub API, Python (a small script that cleans workflow exports).

## Run locally

You need Docker Desktop.

1. Copy the example settings file and open it:

   ```
   cp .env.example .env        # Windows: copy .env.example .env
   ```

2. Generate an encryption key and put it in `.env` as `N8N_ENCRYPTION_KEY`:

   ```
   docker run --rm node:20-alpine node -e "console.log(require('crypto').randomBytes(32).toString('hex'))"
   ```

3. Start n8n:

   ```
   docker compose up -d
   ```

4. Open http://localhost:5678 and create the owner account.
5. In n8n, add your credentials: Telegram, OpenAI, GitHub and a Google service account. They are saved inside n8n and are not stored in this repository.
6. Import a workflow from the `workflows/` folder. Replace `YOUR_CHAT_ID` and `YOUR_SHEET_ID` in the imported nodes, then run it manually once.

### Optional: summary of a link

1. Fill in `TELEGRAM_BOT_TOKEN`, `ALLOWED_USER_ID` and `ASK_SECRET` in `.env`.
2. In n8n, create a **Header Auth** credential: name `X-Ask-Secret`, value = your `ASK_SECRET`.
3. Import `workflows/techpulse-ask.json`, select that credential in the Webhook node and your OpenAI credential in the model node, then publish the workflow.
4. Start the bot: `docker compose --profile ask up -d --build`

Run the bot in one place only (your PC or the server): two programs cannot receive messages with the same token.

To run it on a server, see [deploy/README.md](deploy/README.md).

## Security

- `.env`, API keys, bot tokens and the encryption key are never committed.
- The ask-bot answers only your own Telegram user id, and n8n refuses requests without the shared secret.
- n8n may not call private network addresses (`N8N_SSRF_PROTECTION_ENABLED`), because links come from strangers.
- n8n data lives in a Docker volume, not in this repository.
- Exported workflows keep credentials by name only. Chat IDs and sheet IDs are replaced with placeholders.
- `scripts/sanitize_workflows.py` cleans an export and can check a folder for secrets:

  ```
  python scripts/sanitize_workflows.py --check workflows
  ```

  The same check runs on every push (GitHub Actions) and, if you enable it once with `git config core.hooksPath .githooks`, before every commit.

## Roadmap

- Accuracy self-check for the scores
- An optional Python scoring service (needs hosting and feedback data)

## Project structure

```
workflows/    Exported n8n workflows (sanitized)
ask-bot/      Small Telegram bot: receives a link, sends back the summary
scripts/      sanitize_workflows.py, the secret and id cleaner
deploy/       Compose file and notes for running on a server
.githooks/    pre-commit check
docker-compose.yml    n8n for local use
.env.example          Names of the settings you need (no values)
```

## License

MIT. See [LICENSE](LICENSE).
