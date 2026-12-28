@dp.message(F.text.regexp(r"^/menuBR(?:@\w+)?(?:\s.*)?$"))
@dp.message(Command("menubr"))
@dp.message(Command("menuBR"))
async def menu_br(message: Message):
    if not await is_subscribed(message.from_user.id):
        await show_gate(message)
        return
    await show_menu(message)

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


@dp.callback_query(F.data == "online_all")
async def online_all(callback: CallbackQuery):
    if not await is_subscribed(callback.from_user.id):
        await callback.answer("Сначала подпишись на канал.", show_alert=True)
        return
    await callback.answer("Загружаю все серверы…")
    try:
        servers = await get_server_online()
        entries = format_server_online(servers)
        text = (
            "📋 ПОЛНЫЙ СПИСОК СЕРВЕРОВ BLACK RUSSIA\n\n"
            f"Всего серверов: {len(servers)} + RIO\n\n"
            "<blockquote>" + "\n".join(entries) + "</blockquote>"
        )
        if len(text) > 4000:
            raise ValueError(f"Список слишком длинный для одного сообщения Telegram: {len(text)} символов")
        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🔄 Обновить онлайн", callback_data="online_refresh")],
            [InlineKeyboardButton(text="⬅️ Главное меню", callback_data="home")],
        ])
        await callback.message.answer(text, reply_markup=keyboard, parse_mode="HTML")
    except Exception:
        log.exception("Не удалось отправить полный список серверов одним сообщением")
        await callback.message.answer(
            "⚠️ Не удалось отправить весь список одним сообщением. Возможно, превышен лимит Telegram. Попробуй позже."
        )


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
@dp.message(Command("menuBR", ignore_case=True))
async def menu_br_case(message: Message):
    if not await is_subscribed(message.from_user.id):
        await show_gate(message)
        return
    await show_menu(message)

