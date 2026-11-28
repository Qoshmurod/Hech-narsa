"""FSM storage kept in a JSON file, so unfinished sessions survive a bot restart."""

import copy
import json
import os
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from aiogram.fsm.state import State
from aiogram.fsm.storage.base import BaseStorage, StateType, StorageKey


class JsonStorage(BaseStorage):
    def __init__(self, path: Path) -> None:
        self.path = path
        try:
            self._db: dict[str, dict[str, Any]] = json.loads(path.read_text("utf-8"))
        except (FileNotFoundError, json.JSONDecodeError):
            self._db = {}

    @staticmethod
    def _key(key: StorageKey) -> str:
        return ":".join(str(x) for x in (
            key.bot_id, key.chat_id, key.user_id, key.thread_id, key.business_connection_id, key.destiny,
        ))

    def _save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_name(self.path.name + ".tmp")
        tmp.write_text(json.dumps(self._db, ensure_ascii=False), "utf-8")
        os.replace(tmp, self.path)

    def _put(self, key: StorageKey, field: str, value: Any) -> None:
        k = self._key(key)
        record = self._db.setdefault(k, {})
        record[field] = value
        if not record.get("state") and not record.get("data"):
            del self._db[k]
        self._save()

    async def set_state(self, key: StorageKey, state: StateType = None) -> None:
        self._put(key, "state", state.state if isinstance(state, State) else state)

    async def get_state(self, key: StorageKey) -> str | None:
        return self._db.get(self._key(key), {}).get("state")

    async def set_data(self, key: StorageKey, data: Mapping[str, Any]) -> None:
        self._put(key, "data", copy.deepcopy(dict(data)))

    async def get_data(self, key: StorageKey) -> dict[str, Any]:
        return copy.deepcopy(self._db.get(self._key(key), {}).get("data", {}))

    async def close(self) -> None:
        pass
