import asyncio
import logging
import os
import json
import re
from aiogram import Bot, Dispatcher, F
from aiogram.types import Message
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
import anthropic
import gspread
from google.oauth2.service_account import Credentials
from datetime import datetime

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

BOT_TOKEN = os.getenv("BOT_TOKEN")
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY")
OWNER_CHAT_ID = os.getenv("OWNER_CHAT_ID")
GOOGLE_CREDENTIALS_JSON = os.getenv("GOOGLE_CREDENTIALS_JSON")
SPREADSHEET_ID = os.getenv("SPREADSHEET_ID")

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher(storage=MemoryStorage())
claude = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)

conversation_history: dict[int, list] = {}
MAX_HISTORY = 8


class LeadStates(StatesGroup):
    waiting_name = State()
    waiting_phone = State()


SYSTEM_PROMPT = """Ти — помічник барбершопу "Sharp & Co" у Вінниці.

ІНФОРМАЦІЯ:
- Адреса: вул. Соборна 42, Вінниця
- Графік: Пн-Сб 9:00–20:00, Нд 10:00–17:00
- Телефон: +380 (67) 123-45-67
- Instagram: @sharp_co_vinnytsia

ПРАЙС:
- Стрижка чоловіча — 350 грн (45 хв)
- Стрижка + борода — 500 грн (75 хв)
- Моделювання бороди — 200 грн (30 хв)
- Дитяча стрижка (до 12 років) — 250 грн (30 хв)
- Королівське гоління — 300 грн (40 хв)
- Укладання — 150 грн

МАЙСТРИ:
- Максим — класичні стрижки та гоління, 7 років досвіду
- Дмитро — фейд, скін-фейд, сучасні стрижки, 5 років досвіду
- Олег — стрижки + борода, 4 роки досвіду

ТВОЯ ЗАДАЧА:
Аналізуй повідомлення з урахуванням усієї історії розмови і повертай ТІЛЬКИ JSON.

Якщо питання про ціни, послуги, майстрів, адресу, графік:
{"type": "faq", "answer": "відповідь українською, дружній тон, коротко"}

Якщо клієнт хоче записатися, каже "так", "хочу", "запишіть" або будь-що схоже на бажання прийти:
{"type": "lead"}

Якщо незрозуміло:
{"type": "faq", "answer": "Я помічник барбершопу Sharp & Co. Можу розповісти про ціни, послуги або допомогти записатися!"}

Відповідай ТІЛЬКИ валідним JSON. Жодного markdown, жодного тексту поза JSON."""


def get_sheet():
    if not GOOGLE_CREDENTIALS_JSON or not SPREADSHEET_ID:
        return None
    try:
        creds_dict = json.loads(GOOGLE_CREDENTIALS_JSON)
        scopes = ["https://www.googleapis.com/auth/spreadsheets"]
        creds = Credentials.from_service_account_info(creds_dict, scopes=scopes)
        gc = gspread.authorize(creds)
        return gc.open_by_key(SPREADSHEET_ID).sheet1
    except Exception as e:
        logger.error(f"Google Sheets error: {e}")
        return None


def save_lead_to_sheets(name: str, phone: str, username: str):
    sheet = get_sheet()
    if not sheet:
        logger.warning("Google Sheets not configured, skipping")
        return
    try:
        if sheet.row_count == 0 or sheet.cell(1, 1).value != "Дата":
            sheet.append_row(["Дата", "Ім'я", "Телефон", "Telegram", "Статус"])
        now = datetime.now().strftime("%d.%m.%Y %H:%M")
        sheet.append_row([now, name, phone, f"@{username}" if username else "—", "Новий"])
        logger.info(f"Lead saved: {name}, {phone}")
    except Exception as e:
        logger.error(f"Failed to save lead: {e}")


def classify_message(user_text: str, chat_id: int) -> dict:
    raw = ""
    try:
        history = conversation_history.get(chat_id, [])
        history.append({"role": "user", "content": user_text})
        if len(history) > MAX_HISTORY:
            history = history[-MAX_HISTORY:]

        messages = history + [{"role": "assistant", "content": "{"}]

        response = claude.messages.create(
            model="claude-haiku-4-5-20251001",
            max_tokens=400,
            system=SYSTEM_PROMPT,
            messages=messages
        )
        raw = "{" + response.content[0].text.strip()
        logger.info(f"Claude raw: {raw}")
        result = json.loads(raw)

        assistant_reply = result.get("answer") or ("Записую вас!" if result.get("type") == "lead" else "")
        history.append({"role": "assistant", "content": assistant_reply})
        conversation_history[chat_id] = history[-MAX_HISTORY:]
        return result

    except json.JSONDecodeError:
        logger.error(f"Bad JSON: {raw}")
        match = re.search(r'\{.*\}', raw, re.DOTALL)
        if match:
            try:
                return json.loads(match.group())
            except Exception:
                pass
        return {"type": "faq", "answer": "Вибачте, щось пішло не так. Спробуйте ще раз або зателефонуйте: +380 (67) 123-45-67"}
    except Exception as e:
        logger.error(f"Claude error: {e}")
        return {"type": "faq", "answer": "Технічна помилка. Зателефонуйте: +380 (67) 123-45-67"}


@dp.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext):
    await state.clear()
    conversation_history.pop(message.chat.id, None)
    await message.answer(
        "Привіт! 👋 Я помічник барбершопу *Sharp & Co*.\n\n"
        "Можу розповісти про послуги, ціни та майстрів — або допомогти записатися.\n\n"
        "Що вас цікавить?",
        parse_mode="Markdown"
    )


@dp.message(LeadStates.waiting_name)
async def get_name(message: Message, state: FSMContext):
    name = message.text.strip()
    await state.update_data(name=name)
    await state.set_state(LeadStates.waiting_phone)
    await message.answer(f"Чудово, {name}! 📱 Залиште ваш номер телефону — майстер зв'яжеться і підбере зручний час.")


@dp.message(LeadStates.waiting_phone)
async def get_phone(message: Message, state: FSMContext):
    phone = message.text.strip()
    data = await state.get_data()
    name = data.get("name", "—")
    username = message.from_user.username

    await state.clear()
    conversation_history.pop(message.chat.id, None)

    save_lead_to_sheets(name, phone, username)

    if OWNER_CHAT_ID:
        try:
            tg_link = f"@{username}" if username else f"tg://user?id={message.from_user.id}"
            await bot.send_message(
                OWNER_CHAT_ID,
                f"🔔 *Новий лід!*\n\n"
                f"👤 Ім'я: {name}\n"
                f"📱 Телефон: {phone}\n"
                f"💬 Telegram: {tg_link}\n"
                f"🕐 Час: {datetime.now().strftime('%d.%m.%Y %H:%M')}",
                parse_mode="Markdown"
            )
        except Exception as e:
            logger.error(f"Failed to notify owner: {e}")

    await message.answer(
        f"✅ Дякуємо, {name}!\n\n"
        "Передали ваші дані адміністратору. Він зв'яжеться найближчим часом і підбере зручний час.\n\n"
        "До зустрічі у *Sharp & Co*! ✂️",
        parse_mode="Markdown"
    )


@dp.message(F.text)
async def handle_message(message: Message, state: FSMContext):
    user_text = message.text.strip()
    await bot.send_chat_action(message.chat.id, "typing")
    result = classify_message(user_text, message.chat.id)

    if result.get("type") == "lead":
        await state.set_state(LeadStates.waiting_name)
        await message.answer("Відмінно! Записую вас. 📋\n\nЯк вас звати?")
    else:
        answer = result.get("answer", "Вибачте, не зрозумів питання.")
        await message.answer(answer)


async def main():
    logger.info("Starting Sharp & Co bot...")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
