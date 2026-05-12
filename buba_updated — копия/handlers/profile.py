from aiogram import Router, F, Bot
from aiogram.types import CallbackQuery

from database import get_user
from handlers.admin.sections_text import render_text, safe_answer, safe_edit
from keyboards import (
    profile_keyboard, ref_keyboard, bonus_keyboard
)

router = Router()

def profile_text(user: dict) -> str:
    return render_text(
        "profile",
        name=user.get("full_name") or user.get("username") or "друг",
        user_id=user.get("user_id", ""),
        balance=user["balance"],
        deposited=user["deposited"],
        games_played=user["games_played"],
        max_bet=user["max_bet"],
        min_bet=user["min_bet"],
        turnover=user["turnover"],
        ref_count=user["ref_count"],
        ref_earned=user["ref_earned"],
    )

@router.callback_query(F.data == "profile")
async def show_profile_cb(call: CallbackQuery):
    user = await get_user(call.from_user.id)
    await safe_answer(call.message, profile_text(user), reply_markup=profile_keyboard())
    await call.answer()

@router.callback_query(F.data == "ref_system")
async def ref_system(call: CallbackQuery, bot: Bot):
    user = await get_user(call.from_user.id)
    bot_info = await bot.get_me()
    ref_link = f"https://t.me/{bot_info.username}?start=ref{call.from_user.id}"

    from handlers.admin.settings import load_settings
    s = load_settings()
    text = render_text(
        "ref_system",
        name=user.get("full_name") or user.get("username") or "друг",
        balance=user["balance"],
        ref_count=user["ref_count"],
        ref_earned=user["ref_earned"],
        ref_link=ref_link,
        ref_bonus_regular=s.get("ref_bonus_regular", 2500),
        ref_bonus_premium=s.get("ref_bonus_premium", 5000),
        ref_tasks_required=s.get("ref_tasks_required", 0),
    )
    await safe_edit(call.message, text, reply_markup=ref_keyboard(bot_info.username, call.from_user.id))
    await call.answer()
