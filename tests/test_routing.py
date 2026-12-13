"""Feed real updates through the dispatcher; Telegram API calls are recorded, not sent."""

import datetime

from aiogram import Bot, Dispatcher
from aiogram.client.session.base import BaseSession
from aiogram.methods import SendMessage
from aiogram.types import Chat, Document, Message, Update, User

from bot import texts
from bot.handlers import router


class RecordingSession(BaseSession):
    def __init__(self):
        super().__init__()
        self.calls = []

    async def make_request(self, bot, method, timeout=None):
        self.calls.append(method)
        if isinstance(method, SendMessage):
            return Message(
                message_id=99, date=datetime.datetime.now(), chat=Chat(id=method.chat_id, type="private"),
                text=method.text,
            )
        return True

    async def stream_content(self, *args, **kwargs):  # pragma: no cover
        yield b""

    async def close(self):
        pass


def _update(**message_fields):
    user = User(id=1, is_bot=False, first_name="T")
    msg = Message(message_id=1, date=datetime.datetime.now(), chat=Chat(id=1, type="private"), from_user=user,
                  **message_fields)
    return Update(update_id=1, message=msg)


# The router is module-level and can join only one dispatcher.
dp = Dispatcher(max_file_mb=20)
dp.include_router(router)


async def _run(update):
    session = RecordingSession()
    bot = Bot("42:TEST", session=session)
    await dp.feed_update(bot, update)
    return [c for c in session.calls if isinstance(c, SendMessage)]


async def test_text_is_converted():
    [sent] = await _run(_update(text="Toshkent shahri"))
    assert sent.text == "Toşkent şahri"


async def test_hisob_command_is_not_converted_as_text():
    [sent] = await _run(_update(text="/hisob Bir ikki uch"))
    assert "Soʻzlar: <b>3</b>" in sent.text


async def test_unsupported_document():
    doc = Document(file_id="x", file_unique_id="y", file_name="dastur.exe", file_size=10)
    [sent] = await _run(_update(document=doc))
    assert sent.text == texts.UNSUPPORTED


async def test_too_big_document():
    doc = Document(file_id="x", file_unique_id="y", file_name="a.docx", file_size=30 * 1024 * 1024)
    [sent] = await _run(_update(document=doc))
    assert sent.text == texts.TOO_BIG.format(limit=20)
