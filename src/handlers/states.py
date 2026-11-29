from aiogram.fsm.state import State, StatesGroup


class EntryStates(StatesGroup):
    """Состояния пошагового ввода данных через кнопки."""

    sleep_time = State()
    sleep_quality = State()
    weight = State()
    steps = State()
    exercise = State()
    climb_kind = State()
    climb_attempts = State()
    climb_text = State()
    hang_weight = State()
    hang_text = State()
    food = State()
    # Режим раздела: все текстовые сообщения идут в выбранный раздел,
    # пока не нажата кнопка «Готово» (или «Отмена»).
    section = State()
    day_input = State()
