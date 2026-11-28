from aiogram.fsm.state import State, StatesGroup


class ZipFlow(StatesGroup):
    zip_name = State()     # waiting for the ZIP name
    collecting = State()   # waiting for files
    file_name = State()    # waiting for the name of the first file in the queue
    rename_item = State()  # waiting for a new name of a file already in the list


class ArchiveFlow(StatesGroup):
    rename = State()        # waiting for a new archive name
    merge_select = State()  # choosing archives to merge
    merge_name = State()    # waiting for the merged archive name
