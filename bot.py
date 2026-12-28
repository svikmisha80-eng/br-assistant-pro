import logging
import os

from aiohttp import web
from aiogram import Bot, Dispatcher, F
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton, Update
from aiogram.filters import CommandStart, Command
from aiogram.exceptions import TelegramBadRequest

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("br-assistant")

BOT_TOKEN = os.environ["BOT_TOKEN"]
OWNER_ID = int(os.environ.get("OWNER_ID", "0"))
CHANNEL = os.getenv("CHANNEL_USERNAME", "@promo_blackru")
WEBHOOK_SECRET = os.environ["WEBHOOK_SECRET"]
RENDER_EXTERNAL_URL = os.environ.get("RENDER_EXTERNAL_URL", "").rstrip("/")
WEBHOOK_PATH = f"/telegram/{WEBHOOK_SECRET}"
WEBHOOK_URL = f"{RENDER_EXTERNAL_URL}{WEBHOOK_PATH}"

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
        log.exception("Не удалось проверить подписку. Проверь, что бот добавлен администратором канала.")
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
        f"{title}\n\nЭтот раздел пока является каркасом. Подключение игровых данных и функций добавим следующим этапом.",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="⬅️ Главное меню", callback_data="home")]
        ]),
    )


@dp.callback_query(F.data == "home")
async def home(callback: CallbackQuery):
    if not await is_subscribed(callback.from_user.id):
        await callback.answer("Сначала подпишись на канал.", show_alert=True)
        await callback.message.answer("Доступ закрыт до подписки.", reply_markup=subscribe_keyboard())
        return
    await callback.answer()
    await callback.message.answer("Главное меню:", reply_markup=main_keyboard())


async def health(request: web.Request):
    return web.json_response({"status": "ok", "bot": "BR Assistant PRO"})


async def telegram_webhook(request: web.Request):
    if request.headers.get("X-Telegram-Bot-Api-Secret-Token") != WEBHOOK_SECRET:
        raise web.HTTPUnauthorized(text="Invalid webhook secret")
    try:
        data = await request.json()
        update = Update.model_validate(data, context={"bot": bot})
        await dp.feed_update(bot, update)
    except Exception:
        log.exception("Ошибка обработки Telegram update")
        raise web.HTTPInternalServerError(text="Update processing failed")
    return web.Response(text="OK")


async def on_startup(app: web.Application):
    if not RENDER_EXTERNAL_URL:
        raise RuntimeError("Render не передал RENDER_EXTERNAL_URL")
    await bot.set_webhook(WEBHOOK_URL, secret_token=WEBHOOK_SECRET, drop_pending_updates=True)
    log.info("Webhook установлен: %s", RENDER_EXTERNAL_URL)


async def on_shutdown(app: web.Application):
    await bot.delete_webhook()
    await bot.session.close()


app = web.Application()
app.router.add_get("/", health)
app.router.add_post(WEBHOOK_PATH, telegram_webhook)
app.on_startup.append(on_startup)
app.on_shutdown.append(on_shutdown)

if __name__ == "__main__":
    web.run_app(app, host="0.0.0.0", port=int(os.environ.get("PORT", "10000")))
