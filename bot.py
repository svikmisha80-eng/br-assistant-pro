import asyncio
import logging
import os

from aiogram import Bot, Dispatcher, F
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.filters import CommandStart, Command
from aiogram.exceptions import TelegramBadRequest
from html.parser import HTMLParser
import re
import html
import aiohttp

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("br-assistant")

BOT_TOKEN = os.environ["BOT_TOKEN"]
OWNER_ID = int(os.environ.get("OWNER_ID", "0"))
CHANNEL = os.getenv("CHANNEL_USERNAME", "@promo_blackru")
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")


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

class ServerTableParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.rows = []
        self.row = None
        self.cell = None

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self.row = []
        elif tag in ("td", "th") and self.row is not None:
            self.cell = []

    def handle_data(self, data):
        if self.cell is not None:
            self.cell.append(data)

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self.cell is not None:
            self.row.append(" ".join(" ".join(self.cell).split()))
            self.cell = None
        elif tag == "tr" and self.row is not None:
            if self.row:
                self.rows.append(self.row)
            self.row = None


async def get_server_online():
    url = "https://libertycity.net/servers/black-russia/"
    timeout = aiohttp.ClientTimeout(total=25)
    headers = {"User-Agent": "Mozilla/5.0 (compatible; BRAssistantPRO/1.0)"}
    async with aiohttp.ClientSession(timeout=timeout, headers=headers) as session:
        async with session.get(url) as response:
            if response.status != 200:
                raise RuntimeError(f"LibertyCity HTTP {response.status}")
            source = await response.text()
    parser = ServerTableParser()
    parser.feed(source)
    servers, seen = [], set()
    for row in parser.rows:
        if len(row) < 3:
            continue
        name = row[0].strip()
        match = re.search(r"([0-9][0-9\s\u00a0]*)\s*/\s*([0-9][0-9\s\u00a0]*)", " ".join(row[2:]))
        if not match:
            continue
        current = int(re.sub(r"\D", "", match.group(1)))
        capacity = int(re.sub(r"\D", "", match.group(2)))
        if name and len(name) < 40 and capacity > 0 and name.casefold() not in seen:
            servers.append((name, current, capacity))
            seen.add(name.casefold())
    if not servers:
        raise RuntimeError("Не удалось распознать таблицу серверов")
    return servers


async def send_server_online(message: Message):
    try:
        servers = await get_server_online()
        lines = ["📊 ОНЛАЙН СЕРВЕРОВ BLACK RUSSIA", "",
                 f"Серверов в таблице: {len(servers)}", ""]
        lines.append("<blockquote>")
        for name, current, capacity in servers[:20]:
            lines.append(f"• {html.escape(name)}: {current:,} / {capacity:,}".replace(",", " "))
        lines.append("</blockquote>")
        if len(servers) > 20:
            lines.append(f"<i>Показаны первые 20 из {len(servers)} серверов • LibertyCity — сторонний мониторинг, возможна задержка.</i>")
        lines.append("<i>LibertyCity • сторонний мониторинг • возможна задержка обновления</i>")
        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="📋 Показать все серверы", callback_data="online_all")],
            [InlineKeyboardButton(text="🔄 Обновить онлайн", callback_data="online_refresh")],
            [InlineKeyboardButton(text="🌐 Открыть мониторинг", url="https://libertycity.net/servers/black-russia/")],
            [InlineKeyboardButton(text="⬅️ Главное меню", callback_data="home")],
        ])
        await message.answer("\n".join(lines), reply_markup=keyboard, parse_mode="HTML")
    except Exception:
        log.exception("Не удалось получить онлайн серверов LibertyCity")
        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🔄 Попробовать снова", callback_data="online_refresh")],
            [InlineKeyboardButton(text="🌐 Открыть мониторинг", url="https://libertycity.net/servers/black-russia/")],
            [InlineKeyboardButton(text="⬅️ Главное меню", callback_data="home")],
        ])
        await message.answer("⚠️ Не удалось получить данные мониторинга. Попробуй позже или открой сайт.",
                             reply_markup=keyboard)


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
    if key == "networks":
        text = (
            "🌐 СЕРВЕРЫ BLACK RUSSIA\n\n"
            "Открыть актуальный выбор серверов можно на официальном сайте игры. "
            "Точный онлайн меняется постоянно; бот пока не подключён к официальному API, "
            "поэтому не будет показывать выдуманные цифры.\n\n"
            "Нажми кнопку ниже, чтобы перейти к официальным ресурсам."
        )
        markup = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🌐 Официальный сайт Black Russia", url="https://blackrussia.online/")],
            [InlineKeyboardButton(text="📢 Официальный Telegram", url="https://t.me/br_dev")],
            [InlineKeyboardButton(text="⬅️ Главное меню", callback_data="home")],
        ])
        await callback.message.answer(text, reply_markup=markup)
        return
    if key == "online":
        await send_server_online(callback.message)
        return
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
    if not GROQ_API_KEY:
        await message.answer("ИИ пока не подключён. Владелец должен добавить GROQ_API_KEY в Railway Variables.")
        return

    status = await message.answer("🤖 Думаю над ответом...")
    system_prompt = (
        "Ты — BR Assistant PRO, дружелюбный помощник по игре Black Russia. "
        "Отвечай на русском, понятно и по делу. Помогай с механиками игры, "
        "работой, заработком, транспортом, командами и советами новичкам. "
        "Строго запрещено придумывать названия городов, работы, квесты, команды, цены, "
        "игровые механики, онлайн, расписания, обновления и правила. "
        "Если факт не подтверждён или у тебя нет актуального источника, прямо скажи об этом "
        "и предложи проверить информацию в игре или на официальном сайте. "
        "Не выдавай предположения за факты и не ссылайся на несуществующие игровые функции. "
        "У тебя нет прямого доступа к живому онлайну серверов, аккаунтам или внутриигровому рынку."
    )
    url = "https://api.groq.com/openai/v1/chat/completions"
    try:
        import aiohttp
        timeout = aiohttp.ClientTimeout(total=60)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.post(
                url,
                headers={
                    "Authorization": f"Bearer {GROQ_API_KEY}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": GROQ_MODEL,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": question},
                    ],
                    "temperature": 0.6,
                    "max_tokens": 700,
                },
            ) as response:
                data = await response.json(content_type=None)
                if response.status != 200:
                    log.error("Groq API error %s: %s", response.status, data)
                    await status.edit_text(
                        f"⚠️ Ошибка ИИ: HTTP {response.status}. Проверь ключ Groq и настройки модели."
                    )
                    return

        answer = data["choices"][0]["message"]["content"].strip()
        if not answer:
            raise ValueError("Groq вернул пустой ответ")
        if len(answer) > 4000:
            answer = answer[:4000] + "…"
        await status.edit_text(answer)
    except Exception:
        log.exception("Ошибка обращения к Groq")
        await status.edit_text("⚠️ Не удалось связаться с ИИ. Подробная причина записана в Railway Logs.")

@dp.callback_query(F.data == "online_all")
async def online_all(callback: CallbackQuery):
    if not await is_subscribed(callback.from_user.id):
        await callback.answer("Сначала подпишись на канал.", show_alert=True)
        return
    await callback.answer("Загружаю полный список…")
    try:
        servers = await get_server_online()
        lines = ["📋 ПОЛНЫЙ СПИСОК СЕРВЕРОВ BLACK RUSSIA", "",
                 f"Всего серверов: {len(servers)}", ""]
        entries = [
            f"{index}. {html.escape(name)} — {current:,} / {capacity:,}".replace(",", " ")
            for index, (name, current, capacity) in enumerate(servers, start=1)
        ]
        chunks = []
        current_chunk = []
        current_length = 0
        for entry in entries:
            if current_chunk and current_length + len(entry) + 1 > 3000:
                chunks.append(current_chunk)
                current_chunk = []
                current_length = 0
            current_chunk.append(entry)
            current_length += len(entry) + 1
        if current_chunk:
            chunks.append(current_chunk)
        for index, chunk in enumerate(chunks):
            text = "<blockquote>" + "\\n".join(chunk) + "</blockquote>"
            if index == 0:
                text = (
                    "📋 ПОЛНЫЙ СПИСОК СЕРВЕРОВ BLACK RUSSIA\\n\\n"
                    f"Всего серверов: {len(servers)}\\n\\n" + text
                )
            if index == len(chunks) - 1:
                text += "\\n\\n<i>Источник: LibertyCity • сторонний мониторинг • возможна задержка обновления.</i>"
                keyboard = InlineKeyboardMarkup(inline_keyboard=[
                    [InlineKeyboardButton(text="🔄 Обновить онлайн", callback_data="online_refresh")],
                    [InlineKeyboardButton(text="⬅️ Главное меню", callback_data="home")],
                ])
                await callback.message.answer(text, reply_markup=keyboard, parse_mode="HTML")
            else:
                await callback.message.answer(text, parse_mode="HTML")
    except Exception:
        log.exception("Не удалось загрузить полный список серверов")
        await callback.message.answer("⚠️ Не удалось загрузить полный список. Попробуй позже.")


@dp.callback_query(F.data == "online_refresh")
async def online_refresh(callback: CallbackQuery):
    if not await is_subscribed(callback.from_user.id):
        await callback.answer("Сначала подпишись на канал.", show_alert=True)
        return
    await callback.answer("Обновляю данные…")
    await send_server_online(callback.message)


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
