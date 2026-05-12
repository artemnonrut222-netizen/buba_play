"""
handlers/admin/withdrawals.py
Заявки на вывод: список, одобрить, отклонить.
"""
from aiogram import Router, F, Bot
from aiogram.types import CallbackQuery, Message, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.filters import Filter

from config import ADMIN_IDS
from database import (
    get_pending_withdrawals, get_all_withdrawals,
    get_withdrawal_by_id, update_withdrawal,
    get_user, update_user, add_transaction
)
from keyboards import admin_withdrawals_keyboard, admin_wd_action_keyboard

router = Router()


class IsAdmin(Filter):
    async def __call__(self, event) -> bool:
        uid = getattr(event.from_user, "id", None)
        return uid in ADMIN_IDS


class WdState(StatesGroup):
    waiting_reject_comment = State()
    wd_id = State()


def _wd_text(w: dict) -> str:
    name = f"@{w['username']}" if w.get("username") else w.get("full_name", str(w["user_id"]))
    status_map = {"pending": "⏳ Ожидает", "approved": "✅ Одобрена", "rejected": "❌ Отклонена"}
    return (
        f"💸 <b>Заявка #{w['id']}</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━\n"
        f"👤 Пользователь: {name} (<code>{w['user_id']}</code>)\n"
        f"💰 Сумма: <b>{w['amount']}</b> монет\n"
        f"📋 Реквизиты: <code>{w['requisites']}</code>\n"
        f"📌 Статус: {status_map.get(w['status'], w['status'])}\n"
        f"📅 Создана: {str(w['created_at'])[:16]}\n"
        + (f"💬 Комментарий: {w['comment']}" if w.get("comment") else "")
    )


# ── Список ожидающих заявок ───────────────────────────────────────────────────
@router.callback_query(IsAdmin(), F.data == "adm_withdrawals")
async def adm_withdrawals_list(call: CallbackQuery):
    pending = await get_pending_withdrawals()
    if not pending:
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="📋 Все заявки", callback_data="adm_wd_all")],
            [InlineKeyboardButton(text="← Меню", callback_data="adm_menu")],
        ])
        await call.message.edit_text(
            "💸 <b>Заявки на вывод</b>\n\n<i>Нет новых заявок ✅</i>",
            parse_mode="HTML", reply_markup=kb
        )
        await call.answer()
        return

    await call.message.edit_text(
        f"💸 <b>Заявки на вывод</b> — ожидают: <b>{len(pending)}</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━\n"
        "Нажми на заявку для действий:",
        parse_mode="HTML",
        reply_markup=admin_withdrawals_keyboard(pending)
    )
    await call.answer()


# ── Все заявки (история) ──────────────────────────────────────────────────────
@router.callback_query(IsAdmin(), F.data == "adm_wd_all")
async def adm_wd_all(call: CallbackQuery):
    all_wds = await get_all_withdrawals(limit=30)
    status_map = {"pending": "⏳", "approved": "✅", "rejected": "❌"}
    rows = []
    for w in all_wds:
        name = f"@{w['username']}" if w.get("username") else str(w["user_id"])
        icon = status_map.get(w["status"], "❓")
        rows.append([InlineKeyboardButton(
            text=f"{icon} #{w['id']} {name} — {w['amount']} монет",
            callback_data=f"adm_wd_{w['id']}"
        )])
    rows.append([InlineKeyboardButton(text="← Заявки", callback_data="adm_withdrawals")])
    await call.message.edit_text(
        f"📋 <b>Все заявки</b> (последние {len(all_wds)}):",
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=rows)
    )
    await call.answer()


# ── Открыть конкретную заявку ─────────────────────────────────────────────────
@router.callback_query(IsAdmin(), F.data.startswith("adm_wd_") & ~F.data.startswith("adm_wd_approve") & ~F.data.startswith("adm_wd_reject") & ~F.data.startswith("adm_wd_all"))
async def adm_wd_detail(call: CallbackQuery):
    try:
        wd_id = int(call.data.split("_")[-1])
    except ValueError:
        await call.answer()
        return
    w = await get_withdrawal_by_id(wd_id)
    if not w:
        await call.answer("Заявка не найдена", show_alert=True)
        return
    user = await get_user(w["user_id"])
    w["username"] = user.get("username") if user else None
    w["full_name"] = user.get("full_name") if user else None

    kb = admin_wd_action_keyboard(wd_id) if w["status"] == "pending" else InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="← Назад", callback_data="adm_wd_all")]
    ])
    await call.message.edit_text(_wd_text(w), parse_mode="HTML", reply_markup=kb)
    await call.answer()


# ── Одобрить ──────────────────────────────────────────────────────────────────
@router.callback_query(IsAdmin(), F.data.startswith("adm_wd_approve_"))
async def adm_wd_approve(call: CallbackQuery, bot: Bot):
    wd_id = int(call.data.split("_")[-1])
    w = await get_withdrawal_by_id(wd_id)
    if not w or w["status"] != "pending":
        await call.answer("Заявка уже обработана", show_alert=True)
        return

    await update_withdrawal(wd_id, "approved", call.from_user.id)
    await add_transaction(w["user_id"], "withdraw", -w["amount"], comment=f"Вывод #{wd_id} одобрен")

    await call.message.edit_text(
        f"✅ <b>Заявка #{wd_id} одобрена</b>\n"
        f"├ Пользователь: <code>{w['user_id']}</code>\n"
        f"╰ Сумма: <b>{w['amount']}</b> монет",
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="← К заявкам", callback_data="adm_withdrawals")]
        ])
    )
    try:
        await bot.send_message(
            w["user_id"],
            f"✅ <b>Ваша заявка на вывод одобрена!</b>\n╰ Сумма: <b>{w['amount']}</b> монет\n\nСредства будут переведены по указанным реквизитам.",
            parse_mode="HTML"
        )
    except Exception:
        pass
    # Уведомление в чат выводов
    try:
        from handlers.admin.settings import load_settings
        s = load_settings()
        wd_chat = s.get("withdraw_chat_id")
        if wd_chat:
            user = await get_user(w["user_id"])
            username = f"@{user['username']}" if user and user.get("username") else f"<code>{w['user_id']}</code>"
            await bot.send_message(
                wd_chat,
                f"💸 <b>Вывод одобрен #{wd_id}</b>\n"
                f"👤 {username}\n"
                f"💰 {w['amount']} монет\n"
                f"📋 Реквизиты: <code>{w['requisites']}</code>",
                parse_mode="HTML"
            )
    except Exception:
        pass
    await call.answer("Одобрено ✅")


# ── Отклонить ─────────────────────────────────────────────────────────────────
@router.callback_query(IsAdmin(), F.data.startswith("adm_wd_reject_"))
async def adm_wd_reject_start(call: CallbackQuery, state: FSMContext):
    wd_id = int(call.data.split("_")[-1])
    await state.update_data(wd_id=wd_id)
    await state.set_state(WdState.waiting_reject_comment)
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="← Отмена", callback_data=f"adm_wd_{wd_id}")]
    ])
    await call.message.edit_text(
        f"❌ <b>Отклонить заявку #{wd_id}</b>\n\nВведи причину отказа (или «-» чтобы пропустить):",
        parse_mode="HTML", reply_markup=kb
    )
    await call.answer()


@router.message(IsAdmin(), WdState.waiting_reject_comment)
async def adm_wd_reject_process(message: Message, state: FSMContext, bot: Bot):
    data = await state.get_data()
    await state.clear()
    wd_id = data["wd_id"]
    comment = message.text.strip() if message.text.strip() != "-" else None
    w = await get_withdrawal_by_id(wd_id)
    if not w or w["status"] != "pending":
        await message.answer("Заявка уже обработана.")
        return

    # Возвращаем монеты
    user = await get_user(w["user_id"])
    if user:
        await update_user(w["user_id"], balance=user["balance"] + w["amount"])
        await add_transaction(w["user_id"], "deposit", w["amount"], comment=f"Возврат: заявка #{wd_id} отклонена")

    await update_withdrawal(wd_id, "rejected", message.from_user.id, comment)
    await message.answer(
        f"❌ <b>Заявка #{wd_id} отклонена</b>\n"
        f"├ Монеты возвращены пользователю\n"
        f"╰ Причина: {comment or '—'}",
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="← К заявкам", callback_data="adm_withdrawals")]
        ])
    )
    try:
        reason_text = f"\n╰ Причина: {comment}" if comment else ""
        await bot.send_message(
            w["user_id"],
            f"❌ <b>Ваша заявка на вывод отклонена.</b>\n"
            f"├ Сумма: <b>{w['amount']}</b> монет — возвращена на баланс{reason_text}",
            parse_mode="HTML"
        )
    except Exception:
        pass
    # Уведомление в чат выводов
    try:
        from handlers.admin.settings import load_settings
        s = load_settings()
        wd_chat = s.get("withdraw_chat_id")
        if wd_chat:
            user = await get_user(w["user_id"])
            username = f"@{user['username']}" if user and user.get("username") else f"<code>{w['user_id']}</code>"
            reason_line = f"\n❗ Причина: {comment}" if comment else ""
            await bot.send_message(
                wd_chat,
                f"❌ <b>Вывод отклонён #{wd_id}</b>\n"
                f"👤 {username}\n"
                f"💰 {w['amount']} монет — возвращено{reason_line}",
                parse_mode="HTML"
            )
    except Exception:
        pass
