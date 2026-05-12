"""
handlers/admin/users.py
Список пользователей, профиль, выдать/снять баланс,
история игр / пополнений / выводов, рефералы.
"""
from datetime import datetime, timezone, timedelta
from aiogram import Router, F, Bot
from aiogram.types import CallbackQuery, Message, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.filters import Filter

from config import ADMIN_IDS
from database import (
    get_all_users, get_users_count, get_user,
    update_user, add_transaction,
    get_user_transactions, search_user, get_referrals,
    get_referrals_with_stats
)
from keyboards import admin_users_keyboard, admin_user_profile_keyboard

router = Router()

PAGE_SIZE = 10
MSK = timedelta(hours=3)


class IsAdmin(Filter):
    async def __call__(self, event) -> bool:
        uid = getattr(event.from_user, "id", None)
        return uid in ADMIN_IDS


class AdminUserState(StatesGroup):
    waiting_search   = State()
    waiting_give     = State()
    waiting_take     = State()
    target_user_id   = State()


def fmt_time(ts_str) -> str:
    try:
        dt = datetime.fromisoformat(str(ts_str)).replace(tzinfo=timezone.utc)
        return (dt + MSK).strftime("%d.%m.%Y %H:%M")
    except Exception:
        return str(ts_str)[:16]


# ── Список пользователей ──────────────────────────────────────────────────────
@router.callback_query(IsAdmin(), F.data.startswith("adm_users_"))
async def adm_users_list(call: CallbackQuery):
    offset = int(call.data.split("_")[-1])
    total = await get_users_count()
    users = await get_all_users(limit=PAGE_SIZE, offset=offset)

    text = (
        f"👥 <b>Пользователи</b> ({offset+1}–{min(offset+PAGE_SIZE, total)} из {total})\n"
        "━━━━━━━━━━━━━━━━━━━━━\n"
        "Нажми на пользователя чтобы открыть профиль:"
    )
    try:
        await call.message.edit_text(
            text, parse_mode="HTML",
            reply_markup=admin_users_keyboard(users, offset, total, PAGE_SIZE)
        )
    except Exception:
        pass
    await call.answer()


# ── Поиск ─────────────────────────────────────────────────────────────────────
@router.callback_query(IsAdmin(), F.data == "adm_search_user")
async def adm_search_start(call: CallbackQuery, state: FSMContext):
    await state.set_state(AdminUserState.waiting_search)
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="← Отмена", callback_data="adm_users_0")]
    ])
    await call.message.edit_text(
        "🔍 <b>Поиск пользователя</b>\n\nВведи ID или @username:",
        parse_mode="HTML", reply_markup=kb
    )
    await call.answer()


@router.message(IsAdmin(), AdminUserState.waiting_search)
async def adm_search_process(message: Message, state: FSMContext):
    await state.clear()
    user = await search_user(message.text.strip())
    if not user:
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="← К списку", callback_data="adm_users_0")]
        ])
        await message.answer("❌ Пользователь не найден.", reply_markup=kb)
        return
    await message.answer(
        _user_profile_text(user),
        parse_mode="HTML",
        reply_markup=admin_user_profile_keyboard(user["user_id"])
    )


# ── Рефералы пользователя — ДОЛЖЕН БЫТЬ ДО adm_user_ ─────────────────────────
@router.callback_query(IsAdmin(), F.data.startswith("adm_user_refs_"))
async def adm_user_refs(call: CallbackQuery):
    """Список рефералов конкретного пользователя."""
    user_id = int(call.data.replace("adm_user_refs_", ""))
    owner = await get_user(user_id)
    refs = await get_referrals_with_stats(user_id)

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="← Профиль", callback_data=f"adm_user_{user_id}")]
    ])

    if not refs:
        await call.message.answer(
            f"🔗 <b>Рефералы пользователя</b> <code>{user_id}</code>\n\n"
            "<i>Рефералов нет</i>",
            parse_mode="HTML", reply_markup=kb
        )
        await call.answer()
        return

    from handlers.admin.settings import load_settings
    settings = load_settings()
    required = settings.get("ref_tasks_required", 0)

    cond_text = "без условий (сразу)" if required == 0 else f"{required} заданий"
    ref_earned = owner.get("ref_earned", 0) if owner else 0

    lines = [
        f"🔗 <b>Рефералы</b> <code>{user_id}</code>",
        f"Всего: <b>{len(refs)}</b> | Заработано: <b>{ref_earned}</b> монет",
        f"Условие засчёта: <b>{cond_text}</b>",
        "━━━━━━━━━━━━━━━━━━━━━",
    ]

    for r in refs[:40]:
        uid = r["user_id"]
        if r.get("username"):
            name = f"@{r['username']}"
        elif r.get("full_name"):
            name = r["full_name"]
        else:
            name = "—"
        premium = "💎" if r.get("ref_is_premium") else "👤"
        tasks = r.get("tasks_done", 0)
        if required == 0:
            status = "✅ засчитан" if r.get("ref_bonus_given") else "⏳ ожидает"
        else:
            status = "✅ засчитан" if r.get("ref_bonus_given") else f"⏳ {tasks}/{required} зад."
        lines.append(f"{premium} <code>{uid}</code> {name} — {status}")

    if len(refs) > 40:
        lines.append(f"<i>...и ещё {len(refs) - 40}</i>")

    await call.message.answer("\n".join(lines), parse_mode="HTML", reply_markup=kb)
    await call.answer()


# ── Профиль пользователя ──────────────────────────────────────────────────────
def _user_profile_text(user: dict) -> str:
    uname = f"@{user['username']}" if user.get("username") else "—"
    reg_date = fmt_time(user.get("created_at", "—")).split(" ")[0] if user.get("created_at") else "—"
    return (
        f"👤 <b>Профиль пользователя</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━\n"
        f"🆔 ID: <code>{user['user_id']}</code>\n"
        f"👤 Username: {uname}\n"
        f"📛 Имя: {user.get('full_name') or '—'}\n\n"
        f"💰 Баланс: <b>{user['balance']}</b> монет\n"
        f"💳 Пополнено: <b>{user['deposited']}</b> монет\n"
        f"🎮 Игр сыграно: <b>{user['games_played']}</b>\n"
        f"🔄 Оборот: <b>{user['turnover']}</b> монет\n"
        f"📈 Макс. ставка: <b>{user['max_bet']}</b>\n"
        f"📉 Мин. ставка: <b>{user['min_bet']}</b>\n"
        f"🔗 Рефералов: <b>{user['ref_count']}</b>\n"
        f"📅 Регистрация: {reg_date}"
    )


@router.callback_query(IsAdmin(), F.data.startswith("adm_user_"))
async def adm_user_profile(call: CallbackQuery):
    # Защита: пропускаем служебные суффиксы (refs_, give_, take_ и тд)
    suffix = call.data[len("adm_user_"):]
    if not suffix.lstrip("-").isdigit():
        return
    user_id = int(suffix)
    user = await get_user(user_id)
    if not user:
        await call.answer("Пользователь не найден", show_alert=True)
        return
    try:
        await call.message.edit_text(
            _user_profile_text(user),
            parse_mode="HTML",
            reply_markup=admin_user_profile_keyboard(user_id)
        )
    except Exception:
        # "message is not modified" — просто игнорируем
        pass
    await call.answer()


# ── Выдать монеты ─────────────────────────────────────────────────────────────
@router.callback_query(IsAdmin(), F.data.startswith("adm_give_"))
async def adm_give_start(call: CallbackQuery, state: FSMContext):
    user_id = int(call.data.split("_")[-1])
    await state.update_data(target_user_id=user_id)
    await state.set_state(AdminUserState.waiting_give)
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="← Отмена", callback_data=f"adm_user_{user_id}")]
    ])
    await call.message.edit_text(
        f"➕ <b>Выдать монеты</b>\n\nПользователь: <code>{user_id}</code>\n\nВведи количество монет:",
        parse_mode="HTML", reply_markup=kb
    )
    await call.answer()


@router.message(IsAdmin(), AdminUserState.waiting_give)
async def adm_give_process(message: Message, state: FSMContext, bot: Bot):
    data = await state.get_data()
    await state.clear()
    user_id = data["target_user_id"]

    if not message.text.strip().isdigit():
        await message.answer("❌ Введи целое число.")
        return
    amount = int(message.text.strip())
    user = await get_user(user_id)
    if not user:
        await message.answer("❌ Пользователь не найден.")
        return

    new_balance = user["balance"] + amount
    await update_user(user_id, balance=new_balance)
    await add_transaction(user_id, "admin_give", amount, comment=f"Выдано админом {message.from_user.id}")

    await message.answer(
        f"✅ <b>Выдано {amount} монет</b>\n"
        f"├ Пользователь: <code>{user_id}</code>\n"
        f"╰ Новый баланс: <b>{new_balance}</b>",
        parse_mode="HTML",
        reply_markup=admin_user_profile_keyboard(user_id)
    )
    try:
        await bot.send_message(
            user_id,
            f"🟢 <b>Вам начислено {amount} монет!</b>\n╰ Баланс: <b>{new_balance}</b>",
            parse_mode="HTML"
        )
    except Exception:
        pass


# ── Снять монеты ──────────────────────────────────────────────────────────────
@router.callback_query(IsAdmin(), F.data.startswith("adm_take_"))
async def adm_take_start(call: CallbackQuery, state: FSMContext):
    user_id = int(call.data.split("_")[-1])
    await state.update_data(target_user_id=user_id)
    await state.set_state(AdminUserState.waiting_take)
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="← Отмена", callback_data=f"adm_user_{user_id}")]
    ])
    await call.message.edit_text(
        f"➖ <b>Снять монеты</b>\n\nПользователь: <code>{user_id}</code>\n\nВведи количество монет:",
        parse_mode="HTML", reply_markup=kb
    )
    await call.answer()


@router.message(IsAdmin(), AdminUserState.waiting_take)
async def adm_take_process(message: Message, state: FSMContext, bot: Bot):
    data = await state.get_data()
    await state.clear()
    user_id = data["target_user_id"]

    if not message.text.strip().isdigit():
        await message.answer("❌ Введи целое число.")
        return
    amount = int(message.text.strip())
    user = await get_user(user_id)
    if not user:
        await message.answer("❌ Пользователь не найден.")
        return

    new_balance = max(0, user["balance"] - amount)
    actual = user["balance"] - new_balance
    await update_user(user_id, balance=new_balance)
    await add_transaction(user_id, "admin_take", -actual, comment=f"Снято админом {message.from_user.id}")

    await message.answer(
        f"✅ <b>Снято {actual} монет</b>\n"
        f"├ Пользователь: <code>{user_id}</code>\n"
        f"╰ Новый баланс: <b>{new_balance}</b>",
        parse_mode="HTML",
        reply_markup=admin_user_profile_keyboard(user_id)
    )
    try:
        await bot.send_message(
            user_id,
            f"🔴 <b>С вашего баланса снято {actual} монет.</b>\n╰ Баланс: <b>{new_balance}</b>",
            parse_mode="HTML"
        )
    except Exception:
        pass


# ── История ───────────────────────────────────────────────────────────────────
TYPE_LABELS = {
    "deposit":    "💳 Пополнение",
    "withdraw":   "💸 Вывод",
    "admin_give": "➕ Выдано админом",
    "admin_take": "➖ Снято админом",
    "game_win":   "🏆 Выигрыш в игре",
    "game_loss":  "💣 Проигрыш в игре",
    "tasks":      "📋 Задания",
    "ref":        "🔗 Реферальный бонус",
    "bonus":      "🎁 Бонус",
}


def _history_text(title: str, txs: list, filter_types: list) -> str:
    filtered = [t for t in txs if not filter_types or t["type"] in filter_types]
    if not filtered:
        return f"{title}\n\n<i>Записей нет</i>"
    lines = [title, "━━━━━━━━━━━━━━━━━━━━━"]
    for t in filtered[:20]:
        label = TYPE_LABELS.get(t["type"], t["type"])
        sign = "+" if t["amount"] > 0 else ""
        date = fmt_time(t["created_at"])
        lines.append(f"{label}: <b>{sign}{t['amount']}</b> монет\n  <i>🕐 {date}</i>")
    return "\n".join(lines)


@router.callback_query(IsAdmin(), F.data.startswith("adm_hist_games_"))
async def adm_hist_games(call: CallbackQuery):
    user_id = int(call.data.split("_")[-1])
    txs = await get_user_transactions(user_id, limit=30)
    text = _history_text(f"🎮 <b>История игр</b> — <code>{user_id}</code>", txs, ["game_win", "game_loss"])
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="← Профиль", callback_data=f"adm_user_{user_id}")]
    ])
    try:
        await call.message.edit_text(text, parse_mode="HTML", reply_markup=kb)
    except Exception:
        pass
    await call.answer()


@router.callback_query(IsAdmin(), F.data.startswith("adm_hist_deposits_"))
async def adm_hist_deposits(call: CallbackQuery):
    user_id = int(call.data.split("_")[-1])
    txs = await get_user_transactions(user_id, limit=30)
    text = _history_text(f"💳 <b>История пополнений</b> — <code>{user_id}</code>", txs, ["deposit", "admin_give", "tasks", "ref", "bonus"])
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="← Профиль", callback_data=f"adm_user_{user_id}")]
    ])
    try:
        await call.message.edit_text(text, parse_mode="HTML", reply_markup=kb)
    except Exception:
        pass
    await call.answer()


@router.callback_query(IsAdmin(), F.data.startswith("adm_hist_withdrawals_"))
async def adm_hist_withdrawals(call: CallbackQuery):
    user_id = int(call.data.split("_")[-1])
    txs = await get_user_transactions(user_id, limit=30)
    text = _history_text(f"💸 <b>История выводов</b> — <code>{user_id}</code>", txs, ["withdraw", "admin_take"])
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="← Профиль", callback_data=f"adm_user_{user_id}")]
    ])
    try:
        await call.message.edit_text(text, parse_mode="HTML", reply_markup=kb)
    except Exception:
        pass
    await call.answer()


@router.callback_query(IsAdmin(), F.data.startswith("adm_hist_all_"))
async def adm_hist_all(call: CallbackQuery):
    user_id = int(call.data.split("_")[-1])
    txs = await get_user_transactions(user_id, limit=30)
    text = _history_text(f"📊 <b>Все операции</b> — <code>{user_id}</code>", txs, [])
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="← Профиль", callback_data=f"adm_user_{user_id}")]
    ])
    try:
        await call.message.edit_text(text, parse_mode="HTML", reply_markup=kb)
    except Exception:
        pass
    await call.answer()
