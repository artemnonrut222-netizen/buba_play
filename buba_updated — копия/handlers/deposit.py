"""
handlers/deposit.py

Пополнение баланса:
  1. ⭐ Telegram Stars — бот выставляет invoice, Telegram сам обрабатывает платёж
  2. 💎 CryptoBot    — создаём invoice через Crypto Pay API, даём ссылку + кнопку "Проверить"

Курс звёзд задаётся в админке (bot_settings.json → "stars_rate": монет_за_1_звезду).
Крипто: валюта USDT, курс в монетах за 1 USDT тоже в bot_settings.json → "crypto_rate".
"""

import aiohttp
from aiogram import Router, F, Bot
from aiogram.types import (
    CallbackQuery, Message,
    InlineKeyboardMarkup, InlineKeyboardButton,
    LabeledPrice, PreCheckoutQuery,
)
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

from database import get_user, update_user, add_transaction
from handlers.admin.sections_text import render_text, safe_answer, safe_edit
from config import CRYPTOBOT_TOKEN, CRYPTOBOT_API

router = Router()


def get_rates() -> tuple[int, float]:
    """Возвращает (монет_за_1_звезду, монет_за_1_USDT). 0 = не задан."""
    try:
        from handlers.admin.settings import load_settings
        s = load_settings()
        return s.get("stars_rate", 0), s.get("crypto_rate", 0)
    except Exception:
        return 0, 0


class DepositState(StatesGroup):
    stars_amount   = State()
    crypto_amount  = State()
    crypto_waiting = State()


def deposit_method_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="Telegram Stars", callback_data="dep_stars", style="primary", icon_custom_emoji_id="5337074697295125354"),
            InlineKeyboardButton(text="CryptoBot",      callback_data="dep_crypto", style="primary", icon_custom_emoji_id="5361914370068613491"),
        ],
        [InlineKeyboardButton(text=" Назад", callback_data="profile", style="primary", icon_custom_emoji_id="5255703720078879038")],
    ])


@router.callback_query(F.data == "deposit")
async def deposit_menu(call: CallbackQuery, state: FSMContext):
    await state.clear()
    stars_rate, crypto_rate = get_rates()

    user = await get_user(call.from_user.id)
    await safe_edit(call.message,
        render_text("deposit",
            name=call.from_user.full_name or "",
            balance=user["balance"] if user else 0,
            stars_rate=stars_rate or "не задан",
            crypto_rate=crypto_rate or "не задан",
            cent_rate="",
        ),
        reply_markup=deposit_method_keyboard()
    )
    await call.answer()


# ══════════════════════════════════════════════════════════════════════════════
#  TELEGRAM STARS
# ══════════════════════════════════════════════════════════════════════════════

@router.callback_query(F.data == "dep_stars")
async def dep_stars_start(call: CallbackQuery, state: FSMContext):
    stars_rate, _ = get_rates()
    if not stars_rate:
        await call.answer("❌ Курс звёзд ещё не задан администратором.", show_alert=True)
        return
    await state.set_state(DepositState.stars_amount)
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="← Отмена", callback_data="deposit")],
    ])
    await safe_edit(call.message,
        render_text("deposit_stars",
            name=call.from_user.full_name or "",
            balance=0,
            stars_rate=stars_rate
        ),
        reply_markup=kb
    )
    await call.answer()


@router.message(DepositState.stars_amount)
async def dep_stars_amount(message: Message, state: FSMContext, bot: Bot):
    stars_rate, _ = get_rates()
    raw = message.text.strip()
    if not raw.isdigit() or int(raw) < 1:
        await message.answer("⚠️ Введи целое число звёзд (минимум 1).")
        return

    stars = int(raw)
    coins = stars * stars_rate
    await state.clear()

    await bot.send_invoice(
        chat_id=message.chat.id,
        title="Пополнение баланса",
        description=f"⭐ {stars} звёзд → 💰 {coins} монет",
        payload=f"stars_{message.from_user.id}_{stars}_{coins}",
        currency="XTR",
        prices=[LabeledPrice(label="Монеты", amount=stars)],
        reply_markup=None,
    )


@router.pre_checkout_query()
async def pre_checkout(query: PreCheckoutQuery):
    await query.answer(ok=True)


@router.message(F.successful_payment)
async def stars_payment_done(message: Message):
    payload = message.successful_payment.invoice_payload
    if not payload.startswith("stars_"):
        return
    try:
        # maxsplit=3 — payload = "stars_{user_id}_{stars}_{coins}"
        parts = payload.split("_", 3)
        user_id = int(parts[1])
        coins   = int(parts[3])
    except Exception:
        return

    user = await get_user(user_id)
    if not user:
        return
    await update_user(user_id,
                      balance=user["balance"] + coins,
                      deposited=user["deposited"] + coins)
    await add_transaction(user_id, "deposit", coins,
                          method="stars",
                          comment=f"Stars: {message.successful_payment.total_amount} ⭐")
    await safe_answer(message,
        render_text("deposit_ok",
            name=message.from_user.full_name or "",
            balance=user["balance"] + coins,
            coins=coins
        )
    )
    try:
        from handlers.admin.settings import load_settings
        s = load_settings()
        dep_chat = s.get("deposit_chat_id")
        if dep_chat:
            username = f"@{message.from_user.username}" if message.from_user.username else f"<code>{user_id}</code>"
            await message.bot.send_message(
                dep_chat,
                f"💳 <b>Пополнение (Stars)</b>\n"
                f"👤 {username}\n"
                f"💰 +{coins} монет\n"
                f"⭐ {message.successful_payment.total_amount} звёзд",
                parse_mode="HTML"
            )
    except Exception:
        pass


# ══════════════════════════════════════════════════════════════════════════════
#  CRYPTOBOT (Crypto Pay API)
# ══════════════════════════════════════════════════════════════════════════════

async def cryptobot_create_invoice(amount_usdt: float) -> dict | None:
    headers = {"Crypto-Pay-API-Token": CRYPTOBOT_TOKEN}
    params = {"asset": "USDT", "amount": str(amount_usdt), "expires_in": 3600}
    async with aiohttp.ClientSession() as session:
        try:
            async with session.post(
                f"{CRYPTOBOT_API}/createInvoice",
                headers=headers, json=params,
                timeout=aiohttp.ClientTimeout(total=10)
            ) as resp:
                data = await resp.json()
                if data.get("ok"):
                    return data["result"]
        except Exception:
            pass
    return None


async def cryptobot_check_invoice(invoice_id: int) -> str | None:
    headers = {"Crypto-Pay-API-Token": CRYPTOBOT_TOKEN}
    params = {"invoice_ids": str(invoice_id)}
    async with aiohttp.ClientSession() as session:
        try:
            async with session.get(
                f"{CRYPTOBOT_API}/getInvoices",
                headers=headers, params=params,
                timeout=aiohttp.ClientTimeout(total=10)
            ) as resp:
                data = await resp.json()
                if data.get("ok"):
                    items = data["result"].get("items", [])
                    if items:
                        return items[0]["status"]
        except Exception:
            pass
    return None


@router.callback_query(F.data == "dep_crypto")
async def dep_crypto_start(call: CallbackQuery, state: FSMContext):
    _, crypto_rate = get_rates()
    if not crypto_rate:
        await call.answer("❌ Курс крипто ещё не задан администратором.", show_alert=True)
        return
    await state.set_state(DepositState.crypto_amount)
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="← Отмена", callback_data="deposit")],
    ])
    await safe_edit(call.message,
        render_text("deposit_crypto",
            name=call.from_user.full_name or "",
            balance=0,
            crypto_rate=crypto_rate
        ),
        reply_markup=kb
    )
    await call.answer()


@router.message(DepositState.crypto_amount)
async def dep_crypto_amount(message: Message, state: FSMContext):
    _, crypto_rate = get_rates()
    raw = message.text.strip().replace(",", ".")
    try:
        amount = float(raw)
        assert amount >= 0.1
    except Exception:
        await message.answer("⚠️ Введи корректную сумму в USDT (минимум 0.1, можно дробное: 1.5).")
        return

    coins = int(amount * crypto_rate)
    invoice = await cryptobot_create_invoice(amount)
    if not invoice:
        await message.answer("❌ Ошибка при создании счёта. Проверьте токен CryptoBot в config.py.")
        await state.clear()
        return

    invoice_id = invoice["invoice_id"]
    pay_url    = invoice["bot_invoice_url"]

    await state.update_data(invoice_id=invoice_id, coins=coins, user_id=message.from_user.id, amount=amount)
    await state.set_state(DepositState.crypto_waiting)

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="💳 Оплатить", url=pay_url)],
        [InlineKeyboardButton(text="✅ Проверить оплату", callback_data="dep_crypto_check")],
        [InlineKeyboardButton(text="← Отмена", callback_data="deposit")],
    ])
    await message.answer(
        f"💎 <b>Счёт создан</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━━\n"
        f"├ Сумма: <b>{amount} USDT</b>\n"
        f"├ Начислим: <b>{coins} монет</b>\n"
        f"╰ Счёт действует: <b>1 час</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━━\n"
        "1️⃣ Нажми <b>«Оплатить»</b> и оплати в CryptoBot\n"
        "2️⃣ Вернись и нажми <b>«Проверить оплату»</b>",
        parse_mode="HTML",
        reply_markup=kb
    )


@router.callback_query(DepositState.crypto_waiting, F.data == "dep_crypto_check")
async def dep_crypto_check(call: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    invoice_id = data.get("invoice_id")
    coins      = data.get("coins", 0)
    user_id    = data.get("user_id")
    amount     = data.get("amount", 0)

    status = await cryptobot_check_invoice(invoice_id)

    if status == "paid":
        await state.clear()
        user = await get_user(user_id)
        if user:
            await update_user(user_id,
                              balance=user["balance"] + coins,
                              deposited=user["deposited"] + coins)
            await add_transaction(user_id, "deposit", coins,
                                  method="cryptobot",
                                  comment=f"CryptoBot USDT: {amount}")
        user2 = await get_user(user_id)
        await safe_edit(call.message,
            render_text("deposit_ok",
                name=call.from_user.full_name or "",
                balance=(user2["balance"] if user2 else 0),
                coins=coins
            ),
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text=" Назад", callback_data="back_main", style="primary", icon_custom_emoji_id="5255703720078879038")]
            ])
        )
        try:
            from handlers.admin.settings import load_settings
            s = load_settings()
            dep_chat = s.get("deposit_chat_id")
            if dep_chat:
                u = call.from_user
                username = f"@{u.username}" if u.username else f"<code>{user_id}</code>"
                await call.bot.send_message(
                    dep_chat,
                    f"💳 <b>Пополнение (CryptoBot)</b>\n"
                    f"👤 {username}\n"
                    f"💰 +{coins} монет\n"
                    f"💎 {amount} USDT",
                    parse_mode="HTML"
                )
        except Exception:
            pass
    elif status == "expired":
        await state.clear()
        await call.answer("❌ Счёт истёк. Создай новый.", show_alert=True)
        await call.message.edit_reply_markup(reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="← Назад", callback_data="deposit")]
        ]))
    else:
        await call.answer("⏳ Оплата ещё не поступила. Попробуй чуть позже.", show_alert=True)
