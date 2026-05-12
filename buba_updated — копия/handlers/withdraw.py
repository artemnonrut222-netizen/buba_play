"""
handlers/withdraw.py

Вывод средств для пользователей.
Методы: ⭐ Stars, 💎 USDT (CryptoBot), 💚 PR Gram.
Все настройки (курсы, мин. сумма) берутся из bot_settings.json.
При подаче заявки — уведомление в чат выводов + запись в БД.
"""

from aiogram import Router, F, Bot
from aiogram.types import (
    CallbackQuery, Message,
    InlineKeyboardMarkup, InlineKeyboardButton,
)
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

from database import get_user, update_user, add_transaction, create_withdrawal
from handlers.admin.sections_text import render_text, safe_answer, safe_edit

router = Router()


# ── Состояния ─────────────────────────────────────────────────────────────────
class WithdrawState(StatesGroup):
    choosing_method  = State()  # выбор метода
    entering_amount  = State()  # ввод суммы


# ── Вспомогательные функции ───────────────────────────────────────────────────
def _load() -> dict:
    from handlers.admin.settings import load_settings
    return load_settings()


def _method_label(method: str) -> str:
    return {
        "stars":   "⭐ Telegram Stars",
        "prgram":  "💚 PR Gram",
        "usdt":    "💎 USDT (CryptoBot)",
    }.get(method, method)


def _method_unit(method: str) -> str:
    return {
        "stars":  "Stars",
        "prgram": "PR Gram",
        "usdt":   "USDT",
    }.get(method, "")


def _get_rate(s: dict, method: str) -> float:
    """Монет за 1 единицу вывода (rate)."""
    return {
        "stars":  s.get("wd_stars_rate",  0),
        "prgram": s.get("wd_prgram_rate", 0),
        "usdt":   s.get("wd_usdt_rate",   0),
    }.get(method, 0)


def _get_min_amount(s: dict, method: str) -> int:
    """Минимальная сумма монет для вывода через конкретный метод (или общая)."""
    specific = {
        "stars":  s.get("wd_stars_min",  0),
        "prgram": s.get("wd_prgram_min", 0),
        "usdt":   s.get("wd_usdt_min",   0),
    }.get(method, 0)
    general = s.get("min_withdraw", 0)
    return specific or general or 0


def _details_prompt(method: str) -> str:
    return {
        "stars":  "Введи свой <b>Telegram username</b> (например: @username) для получения Stars:",
        "prgram": "Введи свой <b>PR Gram кошелёк</b> (username или адрес):",
        "usdt":   "Введи свой <b>USDT TRC-20 адрес</b> кошелька:",
    }.get(method, "Введи реквизиты для вывода:")


# ── Клавиатуры ────────────────────────────────────────────────────────────────
def _method_keyboard(s: dict) -> InlineKeyboardMarkup:
    """Показываем только методы у которых задан курс."""
    rows = []
    methods = [
        ("stars",  "Telegram Stars",  "5954135079662916434"),
        ("prgram", "PR Gram",         "5449380056201697322"),
        ("usdt",   "CryptoBot",       "5361914370068613491"),
    ]
    row = []
    for key, label, emoji_id in methods:
        if _get_rate(s, key):
            row.append(InlineKeyboardButton(
                text=label,
                callback_data=f"wd_method_{key}",
                style="primary",
                icon_custom_emoji_id=emoji_id
            ))
            if len(row) == 2:
                rows.append(row)
                row = []
    if row:
        rows.append(row)
    rows.append([InlineKeyboardButton(
        text="Назад",
        callback_data="profile",
        style="primary",
        icon_custom_emoji_id="5255703720078879038"
    )])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def _cancel_keyboard(method: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(
            text="Назад",
            callback_data=f"wd_method_{method}",
            style="primary",
            icon_custom_emoji_id="5255703720078879038"
        )]
    ])


# ══════════════════════════════════════════════════════════════════════════════
#  ВХОД В РАЗДЕЛ ВЫВОДА
# ══════════════════════════════════════════════════════════════════════════════

@router.callback_query(F.data == "withdraw")
async def withdraw_menu(call: CallbackQuery, state: FSMContext):
    await state.clear()
    s = _load()
    user = await get_user(call.from_user.id)
    if not user:
        await call.answer("Профиль не найден", show_alert=True)
        return

    min_w = s.get("min_withdraw", 0)
    has_methods = any(_get_rate(s, m) for m in ("stars", "prgram", "usdt"))

    if not has_methods:
        await call.answer("❌ Вывод временно недоступен — курсы ещё не настроены.", show_alert=True)
        return

    # Текст из секции «withdraw» с подстановкой
    text = render_text("withdraw",
        name=user.get("full_name") or call.from_user.full_name or "друг",
        balance=user["balance"],
        min_withdraw=min_w,
    )
    await safe_edit(call.message, text, reply_markup=_method_keyboard(s))
    await call.answer()


# ══════════════════════════════════════════════════════════════════════════════
#  ВЫБОР МЕТОДА → показываем курс и просим сумму
# ══════════════════════════════════════════════════════════════════════════════

@router.callback_query(F.data.startswith("wd_method_"))
async def wd_choose_method(call: CallbackQuery, state: FSMContext):
    method = call.data.replace("wd_method_", "")
    if method not in ("stars", "prgram", "usdt"):
        await call.answer()
        return

    s = _load()
    rate = _get_rate(s, method)
    if not rate:
        await call.answer("❌ Этот метод временно недоступен.", show_alert=True)
        return

    user = await get_user(call.from_user.id)
    min_coins = _get_min_amount(s, method)
    unit  = _method_unit(method)

    # Сколько единиц получишь за мин. сумму
    min_units = round(min_coins / rate, 4) if rate else "—"

    await state.update_data(method=method)
    await state.set_state(WithdrawState.entering_amount)

    # Кастомные эмодзи и тексты по методу
    METHOD_TEXTS = {
        "stars": (
            f"<tg-emoji emoji-id=\"5954135079662916434\">⭐</tg-emoji> <b>Telegram Stars</b>\n"
            f"<tg-emoji emoji-id=\"5445353829304387411\">💰</tg-emoji> баланс: <b>{user['balance']}</b> монет\n"
            f"<tg-emoji emoji-id=\"5231200819986047254\">📊</tg-emoji> Курс: <b>{rate} монет = 1 Stars</b>\n\n"
            f"Введи сумму в монетах для вывода:"
        ),
        "usdt": (
            f"<tg-emoji emoji-id=\"5361914370068613491\">💎</tg-emoji> <b>CryptoBot</b>\n"
            f"<tg-emoji emoji-id=\"5445353829304387411\">💰</tg-emoji> баланс: <b>{user['balance']}</b> монет\n"
            f"<tg-emoji emoji-id=\"5231200819986047254\">📊</tg-emoji> Курс: <b>{rate} монет → 1 USDT</b>\n\n"
            f"Введи сумму в монетах для вывода:"
        ),
        "prgram": (
            f"<tg-emoji emoji-id=\"5449380056201697322\">💚</tg-emoji> <b>PR Gram</b>\n"
            f"<tg-emoji emoji-id=\"5445353829304387411\">💰</tg-emoji> баланс: <b>{user['balance']}</b> монет\n"
            f"<tg-emoji emoji-id=\"5231200819986047254\">📊</tg-emoji> Курс: <b>{rate} монет = 1 PR Gram</b>\n\n"
            f"Введи сумму в монетах для вывода:"
        ),
    }
    text = METHOD_TEXTS.get(method, (
        f"💰 Твой баланс: <b>{user['balance']}</b> монет\n"
        f"📊 Курс: <b>{rate} монет → 1 {unit}</b>\n\n"
        f"Введи сумму в монетах для вывода:"
    ))

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(
            text="Назад",
            callback_data="withdraw",
            style="primary",
            icon_custom_emoji_id="5255703720078879038"
        )]
    ])
    await safe_edit(call.message, text, reply_markup=kb)
    await call.answer()


# ══════════════════════════════════════════════════════════════════════════════
#  ВВОД СУММЫ
# ══════════════════════════════════════════════════════════════════════════════

@router.message(WithdrawState.entering_amount)
async def wd_enter_amount(message: Message, state: FSMContext):
    data = await state.get_data()
    method = data.get("method", "")
    s = _load()
    rate = _get_rate(s, method)
    min_coins = _get_min_amount(s, method)
    unit = _method_unit(method)

    raw = message.text.strip()
    if not raw.isdigit() or int(raw) < 1:
        await message.answer("❌ Введи целое число монет (например: 5000).")
        return

    amount = int(raw)
    user = await get_user(message.from_user.id)
    if not user:
        await message.answer("Профиль не найден.")
        await state.clear()
        return

    if min_coins and amount < min_coins:
        await message.answer(
            f"❌ Минимальная сумма вывода: <b>{min_coins}</b> монет.\n"
            f"Ты ввёл: <b>{amount}</b>.",
            parse_mode="HTML"
        )
        return

    if amount > user["balance"]:
        await message.answer(
            f"❌ Недостаточно монет.\n"
            f"Баланс: <b>{user['balance']}</b>, запрошено: <b>{amount}</b>.",
            parse_mode="HTML"
        )
        return

    # Сколько получит
    receives = round(amount / rate, 4) if rate else "—"
    label    = _method_label(method)

    # Списываем монеты сразу — реквизиты не требуются, администратор уточнит сам
    new_balance = user["balance"] - amount
    await update_user(message.from_user.id, balance=new_balance)
    await add_transaction(
        message.from_user.id, "withdraw", -amount,
        method=method,
        comment=f"Заявка на вывод: {receives} {unit}"
    )

    # Реквизиты = "без реквизитов" — администратор напишет пользователю сам
    requisites_full = f"[{label}] — без реквизитов"
    wd_id = await create_withdrawal(message.from_user.id, amount, requisites_full)
    await state.clear()

    # Подтверждение пользователю
    await message.answer(
        f"✅ <b>Заявка #{wd_id} отправлена!</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━\n"
        f"├ Метод: <b>{label}</b>\n"
        f"├ Монет: <b>{amount}</b>\n"
        f"├ Получишь: <b>{receives} {unit}</b>\n"
        f"╰ Баланс: <b>{new_balance}</b> монет\n"
        "━━━━━━━━━━━━━━━━━━━━━\n"
        "⏳ Администратор свяжется с тобой для уточнения реквизитов.",
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(
                text="Назад",
                callback_data="back_main",
                style="primary",
                icon_custom_emoji_id="5255703720078879038"
            )]
        ])
    )

    # Уведомление в чат выводов
    try:
        s = _load()
        wd_chat = s.get("withdraw_chat_id")
        if wd_chat:
            uname = message.from_user.username
            user_link = f"@{uname}" if uname else f"<code>{message.from_user.id}</code>"
            await bot.send_message(
                wd_chat,
                f"💸 <b>Новая заявка на вывод #{wd_id}</b>\n"
                "━━━━━━━━━━━━━━━━━━━━━\n"
                f"👤 Пользователь: {user_link}\n"
                f"🆔 ID: <code>{message.from_user.id}</code>\n"
                f"💳 Метод: <b>{label}</b>\n"
                f"💰 Монет: <b>{amount}</b>\n"
                f"📤 Выплатить: <b>{receives} {unit}</b>\n"
                f"📋 Реквизиты: <i>администратор уточнит у пользователя</i>",
                parse_mode="HTML",
                reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                    [
                        InlineKeyboardButton(text="✅ Одобрить", callback_data=f"adm_wd_approve_{wd_id}"),
                        InlineKeyboardButton(text="❌ Отклонить", callback_data=f"adm_wd_reject_{wd_id}"),
                    ]
                ])
            )
    except Exception:
        pass
