from datetime import datetime, timezone, timedelta
from aiogram import Router, F
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton

from database import get_user_transactions
from handlers.admin.sections_text import render_text, safe_edit

router = Router()

MSK = timedelta(hours=3)

TYPE_LABELS = {
    "deposit":    ("💳", "Пополнение"),
    "withdraw":   ("💸", "Вывод"),
    "admin_give": ("🎁", "Начислено админом"),
    "admin_take": ("🔻", "Снято админом"),
    "game_win":   ("🏆", "Выигрыш в игре"),
    "game_loss":  ("💣", "Проигрыш в игре"),
    "tasks":      ("📋", "Задания"),
    "ref":        ("🔗", "Реферальный бонус"),
    "bonus":      ("🎁", "Бонус"),
}


def fmt_time(ts_str: str) -> str:
    try:
        dt = datetime.fromisoformat(str(ts_str)).replace(tzinfo=timezone.utc)
        dt_msk = dt + MSK
        return dt_msk.strftime("%d.%m.%Y %H:%M")
    except Exception:
        return str(ts_str)[:16]


@router.callback_query(F.data == "history")
async def user_history(call: CallbackQuery):
    await call.answer()
    user_id = call.from_user.id
    txs = await get_user_transactions(user_id, limit=30)

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="← Назад", callback_data="profile")]
    ])

    if not txs:
        await safe_edit(call.message,
            render_text("history_empty", name=call.from_user.full_name or "друг"),
            reply_markup=kb
        )
        return

    lines = ["📊 <b>История операций</b>\n━━━━━━━━━━━━━━━━━━━━━"]
    for t in txs:
        emoji, label = TYPE_LABELS.get(t["type"], ("•", t["type"]))
        amount = t["amount"]
        sign = "+" if amount > 0 else ""
        time_str = fmt_time(t["created_at"])
        lines.append(
            f"{emoji} <b>{sign}{amount}</b> монет — {label}\n"
            f"   <i>🕐 {time_str}</i>"
        )

    await call.message.edit_text("\n\n".join(lines), parse_mode="HTML", reply_markup=kb)
