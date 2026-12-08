"""Регрессия: утренний опрос принимает и кнопку, и время текстом.

Баг: сообщение утреннего опроса отправлял планировщик без FSM-состояния,
поэтому свободный текст («00:30») уходил в обычный ввод как время
пробуждения за сегодня, и цепочка засыпание -> пробуждение -> качество -> вес
обрывалась.
"""
from __future__ import annotations

import os
import unittest
from datetime import date, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

os.environ.setdefault("BOT_TOKEN", "123456:ABCDEFghijklmnopqrstuvwxyz0123456789")
os.environ.setdefault("MAIN_CHAT_ID", "123456789")
os.environ.setdefault("SURVEYS_ENABLED", "true")

from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.memory import MemoryStorage

from src.config import settings
from src.handlers import entry, survey
from src.handlers.states import EntryStates

BOT_ID = 42
KEY = StorageKey(
    bot_id=BOT_ID,
    chat_id=settings.MAIN_CHAT_ID,
    user_id=settings.MAIN_CHAT_ID,
)


class FakeBot:
    id = BOT_ID

    async def send_message(self, *args, **kwargs):
        return None


class MorningSurveyTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.storage = MemoryStorage()
        self.ctx = FSMContext(storage=self.storage, key=KEY)

    async def test_scheduled_survey_waits_for_bedtime_text(self):
        """После отправки опроса бот ждёт время засыпания, а не пробуждения."""
        dp = SimpleNamespace(storage=self.storage)
        with patch.object(survey, "_advance_active_to_today", AsyncMock()):
            await survey.send_morning(FakeBot(), dp)

        self.assertEqual(await self.ctx.get_state(), EntryStates.sleep_time.state)
        data = await self.ctx.get_data()
        self.assertEqual(data.get("mode"), "sleep_prev_morning")

    async def test_bedtime_text_continues_to_wake_question(self):
        """Текстовый ответ на вопрос о засыпании ведёт к вопросу о пробуждении."""
        await self.ctx.set_state(EntryStates.sleep_time)
        await self.ctx.set_data({"mode": "sleep_prev_morning"})

        recorded = {}

        async def fake_record(bot, message, mode, t, day_date=None):
            recorded.update(mode=mode, t=t, day_date=day_date)

        async def fake_ask_wake(message):
            recorded["asked_wake"] = True

        message = SimpleNamespace(text="00:30", bot=None, answer=AsyncMock())
        with patch.object(entry, "_record_sleep_time", fake_record), \
                patch.object(entry, "_ask_wake", fake_ask_wake):
            await entry.on_sleep_time(message, self.ctx)

        self.assertEqual(recorded["mode"], "sleep")
        self.assertEqual(recorded["t"], "00:30")
        self.assertEqual(recorded["day_date"], date.today() - timedelta(days=1))
        self.assertTrue(recorded["asked_wake"])
        # Теперь ждём время пробуждения — тоже текстом.
        self.assertEqual(await self.ctx.get_state(), EntryStates.sleep_time.state)
        self.assertEqual((await self.ctx.get_data()).get("mode"), "wake_morning")

    async def test_default_bedtime_button_continues_to_wake_question(self):
        """Кнопка времени по умолчанию тоже переводит цепочку к пробуждению."""
        callback = SimpleNamespace(
            bot=None,
            message=SimpleNamespace(answer=AsyncMock()),
            answer=AsyncMock(),
        )
        with patch.object(entry, "_record_sleep_time", AsyncMock()), \
                patch.object(entry, "_ask_wake", AsyncMock()):
            await entry.cb_survey_sleep_yday_def(callback, self.ctx)

        self.assertEqual(await self.ctx.get_state(), EntryStates.sleep_time.state)
        self.assertEqual((await self.ctx.get_data()).get("mode"), "wake_morning")

    async def test_wake_text_continues_to_quality_with_weight(self):
        """Ответ о пробуждении ведёт к качеству сна и затем к весу."""
        await self.ctx.set_state(EntryStates.sleep_time)
        await self.ctx.set_data({"mode": "wake_morning"})

        with patch.object(entry, "_record_sleep_time", AsyncMock()), \
                patch.object(entry, "_ask_sleep_quality", AsyncMock()):
            message = SimpleNamespace(text="07:30", bot=None, answer=AsyncMock())
            await entry.on_sleep_time(message, self.ctx)

        self.assertEqual(await self.ctx.get_state(), EntryStates.sleep_quality.state)
        self.assertTrue((await self.ctx.get_data()).get("then_weight"))


if __name__ == "__main__":
    unittest.main()
