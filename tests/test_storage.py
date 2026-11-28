import asyncio

from aiogram.fsm.storage.base import StorageKey

from bot.states import ZipFlow
from bot.storage import JsonStorage


def test_state_and_data_survive_reload(tmp_path):
    path = tmp_path / "s.json"
    key = StorageKey(bot_id=1, chat_id=2, user_id=3)

    async def scenario():
        s = JsonStorage(path)
        await s.set_state(key, ZipFlow.collecting)
        await s.set_data(key, {"zip_name": "Noyabr.zip", "items": [{"name": "Bayon'noma.docx"}]})
        data = await s.get_data(key)
        data["items"].append("mutated")  # must not leak into storage

        s2 = JsonStorage(path)
        assert await s2.get_state(key) == ZipFlow.collecting.state
        assert await s2.get_data(key) == {"zip_name": "Noyabr.zip", "items": [{"name": "Bayon'noma.docx"}]}

        await s2.set_state(key, None)
        await s2.set_data(key, {})
        assert JsonStorage(path)._db == {}

    asyncio.run(scenario())
