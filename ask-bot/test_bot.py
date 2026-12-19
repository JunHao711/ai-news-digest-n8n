"""Run: python -m unittest test_bot   (inside ask-bot/, no network needed)"""
import asyncio
import datetime
import logging
import os
import sys
import unittest
from unittest.mock import AsyncMock, patch

import httpx
from telegram import Chat, Message, MessageEntity, Update, User
from telegram.error import BadRequest, NetworkError, TimedOut

import bot

ME, OTHER = 111, 222
os.environ.update(ASK_URL="http://n8n.test/webhook/ask", ASK_SECRET="s")


def message(text, user=ME, entities=(), chat_type="private"):
    return Message(1, datetime.datetime.now(datetime.timezone.utc), Chat(user, chat_type),
                   from_user=User(user, "x", False), text=text, entities=entities)


def link(text, url):
    """A URL entity; offsets count UTF-16 units, as Telegram sends them."""
    start = len(text[:text.index(url)].encode("utf-16-le")) // 2
    return MessageEntity("url", start, len(url))


class FindUrl(unittest.TestCase):
    def check(self, text, url, expected):
        self.assertEqual(bot.find_url(message(text, entities=[link(text, url)])), expected)

    def test_urls(self):
        self.check("https://a.com/x", "https://a.com/x", "https://a.com/x")
        self.check("📰 看看 https://a.com/x 帮我总结", "https://a.com/x", "https://a.com/x")
        self.check("a.com/x", "a.com/x", "https://a.com/x")

    def test_hidden_link_and_none(self):
        hidden = MessageEntity("text_link", 0, 2, url="https://b.com/")
        self.assertEqual(bot.find_url(message("标题", entities=[hidden])), "https://b.com/")
        self.assertIsNone(bot.find_url(message("你好")))


class Split(unittest.TestCase):
    def test_split(self):
        self.assertEqual(bot.split_text("abc"), ["abc"])
        self.assertEqual(bot.split_text("aaa\nbbb", 5), ["aaa", "bbb"])
        self.assertEqual(bot.split_text("x" * 12, 5), ["xxxxx", "xxxxx", "xx"])
        self.assertEqual("".join(bot.split_text("\n" + "y" * 9, 5)).strip(), "y" * 9)


class Logs(unittest.TestCase):
    def test_token_is_hidden_even_in_a_traceback(self):
        with patch.dict(os.environ, TELEGRAM_BOT_TOKEN="1:secret"):
            try:
                raise ValueError("The token `1:secret` was rejected")
            except ValueError:
                record = logging.LogRecord("x", logging.ERROR, "", 0, "bad 1:secret", None, sys.exc_info())
            text = bot.HideToken("%(message)s").format(record)
        self.assertNotIn("secret", text)
        self.assertIn("ValueError", text)


class Ask(unittest.TestCase):
    def ask(self, answer):
        real, seen = httpx.AsyncClient, []

        def handle(request):
            seen.append(request)
            if isinstance(answer, Exception):
                raise answer
            return answer

        with patch.object(bot.httpx, "AsyncClient",
                          lambda **kw: real(transport=httpx.MockTransport(handle), **kw)):
            return asyncio.run(bot.ask("https://a.com")), seen[0]

    def test_ok_sends_secret(self):
        text, request = self.ask(httpx.Response(200, json={"text": "总结"}))
        self.assertEqual(text, "总结")
        self.assertEqual(request.headers["X-Ask-Secret"], "s")

    def test_every_failure_gives_a_text(self):
        for answer, word in [(httpx.Response(403), "出错"), (httpx.Response(404), "出错"),
                             (httpx.Response(500), "出错"), (httpx.Response(200, text="<html>"), "出错"),
                             (httpx.Response(200, json={}), "出错"), (httpx.Response(200, json=[]), "出错"),
                             (httpx.Response(200, json={"text": ""}), "出错"),
                             (httpx.ConnectError("x"), "没有回应"), (httpx.ReadTimeout("x"), "没有回应")]:
            with self.subTest(answer=answer):
                self.assertIn(word, self.ask(answer)[0])


class Send(unittest.TestCase):
    def send(self, *results):
        """Each result is what one try does; returns (number of tries, waits, error)."""
        with patch.object(Message, "reply_text", new=AsyncMock(side_effect=results)) as reply, \
                patch.object(bot.asyncio, "sleep", new=AsyncMock()) as sleep:
            error = None
            try:
                asyncio.run(bot.send(message("x"), "总结"))
            except Exception as e:
                error = e
        return reply.call_count, [c.args[0] for c in sleep.call_args_list], error

    def test_tries_again_after_a_connection_error(self):
        self.assertEqual(self.send(NetworkError("httpx.ConnectError: "), TimedOut(), None), (3, [1, 2], None))

    def test_gives_up_in_the_end(self):
        tries, waits, error = self.send(*[NetworkError("x")] * 6)
        self.assertEqual((tries, waits), (6, [1, 2, 4, 8, 16]))
        self.assertIsInstance(error, NetworkError)

    def test_a_refused_message_is_not_repeated(self):
        tries, _, error = self.send(BadRequest("x"))
        self.assertEqual(tries, 1)
        self.assertIsInstance(error, BadRequest)


class Handler(unittest.TestCase):
    def run_update(self, msg):
        """Route one message through the real filters; returns the texts sent back."""
        handler = bot.build_app("1:x", ME).handlers[0][0]
        update = Update(1, message=msg)
        if not handler.check_update(update):
            return None
        with patch.object(Message, "reply_text", new=AsyncMock()) as reply, \
                patch.object(bot, "ask", new=AsyncMock(return_value="总结")):
            asyncio.run(handler.callback(update, None))
        return [c.args[0] for c in reply.call_args_list]

    def test_only_the_owner_in_private(self):
        self.assertIsNone(self.run_update(message("hi", user=OTHER)))
        self.assertIsNone(self.run_update(message("hi", chat_type="group")))

    def test_replies(self):
        url = "https://a.com"
        self.assertEqual(self.run_update(message(url, entities=[link(url, url)])), ["⏳ 正在阅读…", "总结"])
        self.assertEqual(self.run_update(message("你好")), [bot.HELP])
        self.assertEqual(self.run_update(message("/start")), [bot.HELP])


if __name__ == "__main__":
    unittest.main()
