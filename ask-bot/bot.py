"""Send this bot a link, get a Chinese summary back.

It only receives messages (long polling, no open port) and forwards the link to the n8n workflow
`techpulse-ask`, which reads the page and returns the text to send.
"""
import asyncio
import logging
import os
import sys

import httpx   # installed with python-telegram-bot
from telegram import LinkPreviewOptions, MessageEntity, Update
from telegram.error import BadRequest, InvalidToken, NetworkError
from telegram.ext import ApplicationBuilder, MessageHandler, filters

log = logging.getLogger("ask-bot")

# n8n's worst case is about 125 s (15 s page + 3 AI tries of 35 s + waits)
TIMEOUT = httpx.Timeout(150, connect=10)
MAX_LEN = 3500   # Telegram allows 4096 per message; emoji can count as two
RETRY_WAITS = (1, 2, 4, 8, 16)   # seconds between tries when Telegram cannot be reached
HELP = "把新闻链接贴给我，我会读完再用中文总结给你。"


class HideToken(logging.Formatter):
    """The Telegram library prints the token in some errors (with traceback), so mask it in every log line."""
    def format(self, record):
        text = super().format(record)
        token = os.getenv("TELEGRAM_BOT_TOKEN")
        return text.replace(token, "***") if token else text


def find_url(message):
    """First link in the message, as Telegram itself detected it, or None."""
    found = message.parse_entities([MessageEntity.URL, MessageEntity.TEXT_LINK])
    for entity, text in sorted(found.items(), key=lambda pair: pair[0].offset):
        url = entity.url or text
        return url if "://" in url else f"https://{url}"
    return None


def split_text(text, limit=MAX_LEN):
    """Cut long text into parts, at a line break when there is one."""
    parts = []
    while len(text) > limit:
        cut = text.rfind("\n", 1, limit)
        cut = cut if cut > 0 else limit
        parts.append(text[:cut])
        text = text[cut:].lstrip("\n")
    return parts + [text] if text else parts


async def ask(url):
    """Ask n8n for the summary. Always returns a text for the user, never raises for a service problem."""
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT) as client:
            r = await client.post(os.environ["ASK_URL"], json={"url": url},
                                  headers={"X-Ask-Secret": os.environ["ASK_SECRET"]})
        r.raise_for_status()
        text = r.json()["text"]
        if not isinstance(text, str) or not text.strip():
            raise ValueError("empty text")
        return text
    except httpx.HTTPStatusError as e:
        log.error("n8n answered %s", e.response.status_code)   # 403 = wrong secret, 404 = workflow not active
        return "⚠️ 总结服务出错了，请稍后再试。"
    except httpx.HTTPError as e:
        log.error("n8n not reachable: %r", e)
        return "⚠️ 总结服务没有回应，请稍后再试。"
    except (ValueError, KeyError, TypeError) as e:
        log.error("unexpected answer from n8n: %r", e)
        return "⚠️ 总结服务出错了，请稍后再试。"


async def send(message, text):
    """Reply, and try again when the connection to Telegram fails: a finished summary must not get lost.
    After a timeout the text may arrive twice, which is better than not at all."""
    for wait in (*RETRY_WAITS, None):
        try:
            # plain text on purpose: the summary comes from a web page, so nothing in it is treated as formatting
            await message.reply_text(text, link_preview_options=LinkPreviewOptions(is_disabled=True))
            return
        except BadRequest:   # a NetworkError too, but trying again cannot help
            raise
        except NetworkError as e:
            if wait is None:
                raise
            log.warning("could not send to Telegram, next try in %s s: %r", wait, e)
            await asyncio.sleep(wait)


async def on_message(update, context):
    message = update.message
    url = find_url(message)
    if not url:
        await send(message, HELP)
        return
    await send(message, "⏳ 正在阅读…")
    for part in split_text(await ask(url)):
        await send(message, part)


async def on_error(update, context):
    log.error("%s: %r", "could not answer a message" if update else "receiving messages failed", context.error)


def build_app(token, user_id):
    app = (ApplicationBuilder().token(token)
           .connect_timeout(20).read_timeout(20).write_timeout(20).pool_timeout(20)
           .get_updates_connect_timeout(20).get_updates_pool_timeout(20)
           .build())
    # Only the owner, only in the private chat. Everyone else is ignored without an answer.
    mine = filters.User(user_id) & filters.ChatType.PRIVATE & filters.UpdateType.MESSAGE
    app.add_handler(MessageHandler(mine & filters.TEXT, on_message))
    app.add_error_handler(on_error)
    return app


def main():
    handler = logging.StreamHandler()
    handler.setFormatter(HideToken("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    logging.basicConfig(level=logging.INFO, handlers=[handler])
    logging.getLogger("httpx").setLevel(logging.WARNING)   # its INFO lines contain the bot token
    missing = [k for k in ("TELEGRAM_BOT_TOKEN", "ALLOWED_USER_ID", "ASK_URL", "ASK_SECRET") if not os.getenv(k)]
    if missing:
        sys.exit("Missing settings: " + ", ".join(missing))
    app = build_app(os.environ["TELEGRAM_BOT_TOKEN"], int(os.environ["ALLOWED_USER_ID"]))
    try:
        app.run_polling(allowed_updates=[Update.MESSAGE], bootstrap_retries=-1)
    except InvalidToken:
        sys.exit("Telegram rejected TELEGRAM_BOT_TOKEN")   # the original error text contains the token


if __name__ == "__main__":
    main()
