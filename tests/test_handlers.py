from types import SimpleNamespace
from unittest.mock import AsyncMock

from bot import texts
from bot.handlers import cmd_hisob, on_inline, on_text, split_message


def _message(text=None, reply=None):
    return SimpleNamespace(text=text, reply_to_message=reply, answer=AsyncMock())


def test_split_message_respects_limit_and_lines():
    text = "\n".join(["shahar " * 50] * 30)
    chunks = split_message(text, limit=1000)
    assert all(len(c) <= 1000 for c in chunks)
    assert "".join(chunks).replace("\n", "").replace(" ", "") == text.replace("\n", "").replace(" ", "")


def test_split_message_without_spaces():
    assert split_message("a" * 2500, limit=1000) == ["a" * 1000, "a" * 1000, "a" * 500]


async def test_on_text_sends_plain_text():
    msg = _message("<b>Choy</b> & shakar")
    await on_text(msg)
    msg.answer.assert_awaited_once_with("<b>Çoy</b> & şakar", parse_mode=None)


async def test_on_text_unchanged():
    msg = _message("Salom")
    await on_text(msg)
    msg.answer.assert_awaited_once_with(texts.UNCHANGED)


async def test_hisob_with_args_and_reply():
    msg = _message()
    await cmd_hisob(msg, SimpleNamespace(args="Bir ikki. Uch!"))
    assert "Soʻzlar: <b>3</b>" in msg.answer.await_args.args[0]
    assert "Gaplar: <b>2</b>" in msg.answer.await_args.args[0]

    msg = _message(reply=SimpleNamespace(text=None, caption="Bir soʻz"))
    await cmd_hisob(msg, SimpleNamespace(args=None))
    assert "Soʻzlar: <b>2</b>" in msg.answer.await_args.args[0]

    msg = _message()
    await cmd_hisob(msg, SimpleNamespace(args=None))
    msg.answer.assert_awaited_once_with(texts.HISOB_USAGE)


async def test_inline():
    query = SimpleNamespace(query=" choy ", answer=AsyncMock())
    await on_inline(query)
    [result] = query.answer.await_args.args[0]
    assert result.input_message_content.message_text == "çoy"
