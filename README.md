# ai-techpulse-bot

An AI/IT news briefing agent built with n8n.

Every 3 days it collects news from several sources, lets an AI Agent decide what is really important, and sends one short digest to Telegram.

## Why
AI/IT changes fast. Checking many sites by hand is slow and I miss important news. This bot filters the noise and keeps only the signal.

## Stages
- [x] Basic: Schedule Trigger -> Hacker News top 20 -> AI summary -> Telegram
- [x] Intermediate: more sources (Reddit, arXiv, RSS), dedupe, importance score (1-10), history log, grouped digest
- [~] Advanced: weekly report with content ideas and an Agent-as-Judge are done. Accuracy self-check and the optional Python scoring service are pending (they need hosting and feedback data).

Sources: Hacker News, OpenAI, Hugging Face blog, AWS ML Blog, Google DeepMind, Mistral, GitHub, HF Daily Papers. Not included: Reddit, arXiv.

Workflows: techpulse-intermediate (digest), techpulse-weekly (weekly report), techpulse-error-alert (error notice). Chat ID and Sheet ID in the JSON files are placeholders.

See docs/requirement-1-AI-IT情报速报.md for details.

## Tech
n8n (self-hosted with Docker), OpenAI API, Telegram Bot API, Hacker News API.

## Run locally
Requires Docker Desktop.

1. Copy the example env file and fill it in:

```
copy .env.example .env
```

2. Generate an encryption key and put it in .env as N8N_ENCRYPTION_KEY:

```
docker run --rm node:20-alpine node -e "console.log(require('crypto').randomBytes(32).toString('hex'))"
```

3. Start n8n:

```
docker compose up -d
```

4. Open http://localhost:5678 and create the owner account.
5. In n8n, add the Telegram and OpenAI credentials (they are not stored in this repo).
6. Import a workflow from the workflows/ folder.

## Security
- .env, API keys, bot tokens and the encryption key are never committed.
- n8n data lives in a Docker volume, not in this repo.
- Exported workflows are checked for secrets before committing.

## Structure
- docker-compose.yml : n8n service
- .env.example : required variables (names only)
- workflows/ : exported n8n workflows
- docs/ : requirements and notes
- services/ : optional Python scoring service (Advanced stage)
