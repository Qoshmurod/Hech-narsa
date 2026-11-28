import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.client.telegram import TelegramAPIServer
from aiogram.enums import ParseMode
from aiogram.types import BotCommand

from .config import load_config
from .handlers import routers
from .middleware import AccessMiddleware, UserLockMiddleware
from .storage import JsonStorage


async def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    cfg = load_config()
    cfg.data_dir.mkdir(parents=True, exist_ok=True)

    session = None
    if cfg.api_url:
        # Local Bot API server: files up to 2000 MB instead of 20/50 MB.
        session = AiohttpSession(api=TelegramAPIServer.from_base(cfg.api_url, is_local=True), timeout=1800)
        logging.info("Using local Bot API server at %s", cfg.api_url)
    else:
        logging.warning("TELEGRAM_API_URL is not set: Telegram limits files to 20 MB in / 50 MB out.")

    bot = Bot(cfg.token, session=session, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    dp = Dispatcher(storage=JsonStorage(cfg.data_dir / "sessions.json"), data_dir=cfg.data_dir, limits=cfg.limits)
    access, lock = AccessMiddleware(cfg.allowed_users), UserLockMiddleware()
    for observer in (dp.message, dp.callback_query):
        observer.outer_middleware(access)
        observer.outer_middleware(lock)
    dp.include_routers(*routers)

    await bot.set_my_commands([
        BotCommand(command="start", description="Bosh menyu"),
        BotCommand(command="help", description="Yordam"),
        BotCommand(command="cancel", description="Joriy ishni bekor qilish"),
    ])
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
