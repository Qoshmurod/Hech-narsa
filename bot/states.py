from aiogram.fsm.state import State, StatesGroup


class ZipFlow(StatesGroup):
    zip_name = State()    # waiting for the ZIP name
    collecting = State()  # waiting for files
    file_name = State()   # waiting for the name of the file just uploaded
