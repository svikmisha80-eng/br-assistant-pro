import os
import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, HTTPException
from aiogram import Bot, Dispatcher, F
from aiogram.types import (
    Update, Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
)
from aiogram.filters import CommandStart, Command
from aiogram.exceptions import TelegramBadRequest

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("br-assistant")

BOT_TOKEN = os.environ["BOT_TOKEN"]
OWNER_ID = int(os.environ["OWNER_ID"])
CHANNEL = os.getenv("CHANNEL_USERNAME", "@promo_blackru")
WEBHOOK_SECRET = os.getenv("WEBHOOK_SECRET", "change-this-secret")
PUBLIC_URL = os.getenv("RENDER_EXTERNAL_URL", "").rstrip("/")

bot = Bot(BOT_TOKEN)
dp = Dispatcher()

SECTIONS = [
    ("🌐 Сети", "networks"),
    ("🎁 Кейсы", "cases"),
    ("🏆 Black Pass", "blackpass"),
    ("🌪 Кубок Шторма", "storm"),
    ("📅 Календарь", "calendar"),
    ("📊 Онлайн серверов", "online"),
    ("🚗 Сравнение машин", "cars"),
    ("🏢 Бизнесы и карта", "businesses"),
    ("🛠 Крафты", "crafts"),
    ("💎 Аксессуары", "accessories"),
    ("👕 Скины", "skins"),
    ("📚 Команды", "commands"),
]

def main_keyboard():
    rows = []
    for i in range(0, len(SECTIONS), 2):
        rows.append([
            InlineKeyboardButton(text=SECTIONS[i][0], callback_data=f"section:{SECTIONS[i][1]}")
        ] + (
            [InlineKeyboardButton(text=SECTIONS[i+1][0], callback_data=f"section:{SECTIONS[i+1][1]}")]
            if i + 1 < len(SECTIONS) else []
        ))
    return InlineKeyboardMarkup(inline_keyboard=rows)

def subscribe_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📢 Подписаться на канал", url=f"https://t.me/{CHANNEL.lstrip('@')}")],
        [InlineKeyboardButton(text="🔄 Проверить подписку", callback_data="check_sub")]
    ])

async def is_subscribed(user_id: int) -> bool:
    try:
        member = await bot.get_chat_member(CHANNEL, user_id)
        return member.status in ("creator", "administrator", "member")
    except TelegramBadRequest as exc:
        log.warning("Subscription check failed: %s", exc)
        return False

async def show_gate(message: Message):
    await message.answer(
        "Чтобы пользоваться BR Assistant PRO, подпишись на наш канал "
        f"{CHANNEL}, затем нажми «Проверить подписку».",
        reply_markup=subscribe_keyboard()
    )

@dp.message(CommandStart())
async def start(message: Message):
    if not await is_subscribed(message.from_user.id):
        await show_gate(message)
        return
    await message.answer(
        f"Привет, {message.from_user.first_name}! 👋\n\n"
        "Добро пожаловать в BR Assistant PRO.\nВыбери нужный раздел:",
        reply_markup=main_keyboard()
    )

@dp.message(Command("admin"))
async def admin(message: Message):
    if message.from_user.id != OWNER_ID:
        await message.answer("⛔ Нет доступа.")
        return
    await message.answer(
        "👑 Панель владельца\n\n"
        f"ID владельца: {OWNER_ID}\nКанал проверки: {CHANNEL}\n"
        "Проверка подписки активна."
    )

@dp.callback_query(F.data == "check_sub")
async def check_sub(callback: CallbackQuery):
    if await is_subscribed(callback.from_user.id):
        await callback.answer("Подписка подтверждена!", show_alert=True)
        await callback.message.answer(
            f"Привет, {callback.from_user.first_name}! 👋\n\n"
            "Добро пожаловать в BR Assistant PRO.",
            reply_markup=main_keyboard()
        )
    else:
        await callback.answer("Подписка пока не найдена. Подпишись и попробуй снова.", show_alert=True)

@dp.callback_query(F.data.startswith("section:"))
async def section(callback: CallbackQuery):
    if not await is_subscribed(callback.from_user.id):
        await callback.answer("Сначала подпишись на канал.", show_alert=True)
        await callback.message.answer("Доступ закрыт до подписки.", reply_markup=subscribe_keyboard())
        return

    key = callback.data.split(":", 1)[1]
    title = dict((v, k) for k, v in SECTIONS).get(key, "Раздел")
    await callback.answer()
    await callback.message.answer(
        f"{title}\n\nЭтот раздел добавлен в структуру проекта. "
        "Подключение реальных игровых данных и функций будет следующим этапом.",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="⬅️ Главное меню", callback_data="home")]
        ])
    )

@dp.callback_query(F.data == "home")
async def home(callback: CallbackQuery):
    if not await is_subscribed(callback.from_user.id):
        await callback.answer("Сначала подпишись на канал.", show_alert=True)
        await callback.message.answer("Доступ закрыт до подписки.", reply_markup=subscribe_keyboard())
        return
    await callback.answer()
    await callback.message.answer("Главное меню:", reply_markup=main_keyboard())

@dp.message(Command("id"))
async def get_id(message: Message):
    await message.answer(f"Твой Telegram ID: {message.from_user.id}")

@asynccontextmanager
async def lifespan(app: FastAPI):
    if not PUBLIC_URL:
        log.warning("RENDER_EXTERNAL_URL is empty; webhook will not be configured.")
    else:
        await bot.set_webhook(
            url=f"{PUBLIC_URL}/telegram/{WEBHOOK_SECRET}",
            allowed_updates=dp.resolve_used_update_types()
        )
        log.info("Webhook configured.")
    yield
    await bot.delete_webhook()
    await bot.session.close()

app = FastAPI(lifespan=lifespan)

@app.get("/")
async def health():
    return {"status": "ok", "service": "BR Assistant PRO"}

@app.post("/telegram/{secret}")
async def telegram_webhook(secret: str, request: Request):
    if secret != WEBHOOK_SECRET:
        raise HTTPException(status_code=403, detail="Forbidden")
    data = await request.json()
    update = Update.model_validate(data, context={"bot": bot})
    await dp.feed_update(bot, update)
    return {"ok": True}
