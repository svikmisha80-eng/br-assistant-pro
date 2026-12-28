import asyncio
import logging
import os

from aiogram import Bot, Dispatcher, F
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.filters import CommandStart, Command
from aiogram.exceptions import TelegramBadRequest

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("br-assistant")

BOT_TOKEN = os.environ["BOT_TOKEN"]
OWNER_ID = int(os.environ.get("OWNER_ID", "0"))
CHANNEL = os.getenv("CHANNEL_USERNAME", "@promo_blackru")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")


bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

SECTIONS = [
    ("🌐 Сети", "networks"), ("🎁 Кейсы", "cases"),
    ("🏆 Black Pass", "blackpass"), ("🌪 Кубок Шторма", "storm"),
    ("📅 Календарь", "calendar"), ("📊 Онлайн серверов", "online"),
    ("🚗 Сравнение машин", "cars"), ("🏢 Бизнесы и карта", "businesses"),
    ("🛠 Крафты", "crafts"), ("💎 Аксессуары", "accessories"),
    ("👕 Скины", "skins"), ("📚 Команды", "commands"),
]

def main_keyboard():
    rows = []
    for i in range(0, len(SECTIONS), 2):
        row = [InlineKeyboardButton(text=SECTIONS[i][0], callback_data=f"section:{SECTIONS[i][1]}")]
        if i + 1 < len(SECTIONS):
            row.append(InlineKeyboardButton(text=SECTIONS[i + 1][0], callback_data=f"section:{SECTIONS[i + 1][1]}"))
        rows.append(row)
    return InlineKeyboardMarkup(inline_keyboard=rows)

def subscribe_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📢 Подписаться на канал", url=f"https://t.me/{CHANNEL.lstrip('@')}")],
        [InlineKeyboardButton(text="🔄 Проверить подписку", callback_data="check_sub")],
    ])

async def is_subscribed(user_id: int) -> bool:
    try:
        member = await bot.get_chat_member(CHANNEL, user_id)
        return member.status in ("creator", "administrator", "member")
    except TelegramBadRequest:
        log.exception("Не удалось проверить подписку. Добавь бота администратором канала.")
        return False

async def show_gate(message: Message):
    await message.answer(
        f"Чтобы пользоваться BR Assistant PRO, подпишись на канал {CHANNEL}, затем нажми «Проверить подписку».",
        reply_markup=subscribe_keyboard(),
    )

async def show_menu(message: Message):
    await message.answer(
        f"Привет, {message.from_user.first_name}! 👋\n\nДобро пожаловать в BR Assistant PRO.\nВыбери нужный раздел:",
        reply_markup=main_keyboard(),
    )

@dp.message(CommandStart())
async def start(message: Message):
    if not await is_subscribed(message.from_user.id):
        await show_gate(message)
        return
    await show_menu(message)

@dp.message(Command("admin"))
async def admin(message: Message):
    if message.from_user.id != OWNER_ID or OWNER_ID == 0:
        await message.answer("⛔ Нет доступа.")
        return
    await message.answer(
        f"👑 Панель владельца\n\nID владельца: {OWNER_ID}\nКанал проверки: {CHANNEL}\nПроверка подписки активна."
    )

@dp.message(Command("id"))
async def get_id(message: Message):
    await message.answer(f"Твой Telegram ID: {message.from_user.id}")

@dp.callback_query(F.data == "check_sub")
async def check_sub(callback: CallbackQuery):
    if await is_subscribed(callback.from_user.id):
        await callback.answer("Подписка подтверждена!", show_alert=True)
        await callback.message.answer("Добро пожаловать в BR Assistant PRO!", reply_markup=main_keyboard())
    else:
        await callback.answer("Подписка пока не найдена. Подпишись и попробуй снова.", show_alert=True)

@dp.callback_query(F.data.startswith("section:"))
async def section(callback: CallbackQuery):
    if not await is_subscribed(callback.from_user.id):
        await callback.answer("Сначала подпишись на канал.", show_alert=True)
        await callback.message.answer("Доступ закрыт до подписки.", reply_markup=subscribe_keyboard())
        return
    key = callback.data.split(":", 1)[1]
    title = dict((value, label) for label, value in SECTIONS).get(key, "Раздел")
    await callback.answer()
    await callback.message.answer(
        f"{title}\n\nЭтот раздел пока в разработке. Подключение игровых данных и функций добавим следующим этапом.",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="⬅️ Главное меню", callback_data="home")]
        ]),
    )


@dp.message(F.text & ~F.text.startswith("/"))
async def ai_answer(message: Message):
    if not await is_subscribed(message.from_user.id):
        await show_gate(message)
        return
    question = (message.text or "").strip()
    if not question:
        return
    if not GEMINI_API_KEY:
        await message.answer("ИИ пока не настроен. Владелец должен добавить GEMINI_API_KEY в Railway Variables.")
        return

    status = await message.answer("🤖 Думаю над ответом...")
    prompt = (
        "Ты — BR Assistant PRO, дружелюбный помощник по игре Black Russia. "
        "Отвечай на русском, понятно и по делу. Помогай с механиками игры, "
        "работой, заработком, транспортом, командами и советами новичкам. "
        "Не выдумывай точные цены, онлайн, расписания, обновления или правила, "
        "если не уверен: честно скажи, что данные могут измениться, и предложи проверить их в игре. "
        "Не утверждай, что имеешь доступ к аккаунту или серверам игрока. "
        "Вопрос игрока: " + question
    )
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent"
    try:
        import aiohttp
        timeout = aiohttp.ClientTimeout(total=45)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.post(
                url,
                headers={"x-goog-api-key": GEMINI_API_KEY},
                json={"contents": [{"parts": [{"text": prompt}]}],
                      "generationConfig": {"temperature": 0.6, "maxOutputTokens": 700}},
            ) as response:
                data = await response.json()
                if response.status != 200:
                    log.error("Gemini API error %s: %s", response.status, data)
                    await status.edit_text("Не получилось получить ответ от ИИ. Попробуй немного позже.")
                    return
        answer = data["candidates"][0]["content"]["parts"][0]["text"].strip()
        if len(answer) > 4000:
            answer = answer[:4000] + "…"
        await status.edit_text(answer)
    except Exception:
        log.exception("Ошибка обращения к Gemini")
        await status.edit_text("Произошла ошибка при обращении к ИИ. Попробуй ещё раз.")

@dp.callback_query(F.data == "home")
async def home(callback: CallbackQuery):
    if not await is_subscribed(callback.from_user.id):
        await callback.answer("Сначала подпишись на канал.", show_alert=True)
        await callback.message.answer("Доступ закрыт до подписки.", reply_markup=subscribe_keyboard())
        return
    await callback.answer()
    await callback.message.answer("Главное меню:", reply_markup=main_keyboard())

async def main():
    await bot.delete_webhook(drop_pending_updates=True)
    log.info("BR Assistant PRO запущен через Telegram polling")
    try:
        await dp.start_polling(bot)
    finally:
        await bot.session.close()

if __name__ == "__main__":
    asyncio.run(main())
