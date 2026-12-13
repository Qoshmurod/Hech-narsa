"""Feed real updates through the dispatcher; Telegram API calls are recorded, not sent."""

import datetime
from pathlib import Path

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
            ).as_(bot)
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


class FileSession(RecordingSession):
    """Also serves file downloads: every download returns self.content; sent documents are kept."""

    def __init__(self, content: bytes):
        super().__init__()
        self.content = content
        self.sent_files: list[bytes] = []

    async def make_request(self, bot, method, timeout=None):
        from aiogram.methods import GetFile, SendDocument
        from aiogram.types import File

        if isinstance(method, GetFile):
            self.calls.append(method)
            return File(file_id=method.file_id, file_unique_id="u", file_path="documents/x")
        if isinstance(method, SendDocument):
            self.calls.append(method)
            self.sent_files.append(Path(method.document.path).read_bytes())
            return Message(
                message_id=50, date=datetime.datetime.now(), chat=Chat(id=method.chat_id, type="private"),
                document=Document(file_id=f"sent-{len(self.sent_files)}", file_unique_id="s",
                                  file_name=method.document.filename),
            ).as_(bot)
        return await super().make_request(bot, method, timeout)

    async def stream_content(self, *args, **kwargs):
        yield self.content


async def test_docx_upload_offers_font_button_and_applies_it(tmp_path):
    import docx
    from aiogram.methods import SendDocument
    from aiogram.types import CallbackQuery

    from bot.fonts import FONT

    path = tmp_path / "a.docx"
    d = docx.Document()
    d.add_paragraph("Toshkent shahri")
    d.save(path)

    session = FileSession(path.read_bytes())
    bot = Bot("42:TEST", session=session)
    doc = Document(file_id="up", file_unique_id="u1", file_name="Hisobot.docx", file_size=path.stat().st_size)
    await dp.feed_update(bot, _update(document=doc))

    [sent] = [c for c in session.calls if isinstance(c, SendDocument)]
    assert sent.document.filename == "Hisobot.docx"
    button = sent.reply_markup.inline_keyboard[0][0]

    # The user presses the button; the bot downloads its own converted file again.
    converted = tmp_path / "converted.docx"
    converted.write_bytes(session.sent_files[0])
    session.content = converted.read_bytes()
    user = User(id=1, is_bot=False, first_name="T")
    msg = Message(message_id=50, date=datetime.datetime.now(), chat=Chat(id=1, type="private"), from_user=user)
    callback = CallbackQuery(id="c", from_user=user, chat_instance="ci", message=msg, data=button.callback_data)
    await dp.feed_update(bot, Update(update_id=2, callback_query=callback))

    assert len(session.sent_files) == 2
    result = tmp_path / "font.docx"
    result.write_bytes(session.sent_files[1])
    run = docx.Document(result).paragraphs[0].runs[0]
    assert run.text == "Toşkent şahri"
    assert (run.font.name, run.font.size.pt) == (FONT, 14.0)

    # A second press finds nothing: the job is used up.
    session.calls.clear()
    await dp.feed_update(bot, Update(update_id=3, callback_query=callback))
    assert not [c for c in session.calls if isinstance(c, SendDocument)]


async def test_txt_upload_has_no_font_button(tmp_path):
    from aiogram.methods import SendDocument

    session = FileSession(b"choy")
    bot = Bot("42:TEST", session=session)
    doc = Document(file_id="up", file_unique_id="u1", file_name="a.txt", file_size=4)
    await dp.feed_update(bot, _update(document=doc))
    [sent] = [c for c in session.calls if isinstance(c, SendDocument)]
    assert sent.reply_markup is None
    assert session.sent_files == ["çoy".encode()]
