from aiogram import Router, F
from aiogram.types import CallbackQuery
from datetime import datetime, timedelta

from database import get_user, update_user, add_transaction
from keyboards import help_keyboard, back_main_keyboard, bonus_keyboard
from handlers.admin.sections_text import render_text, safe_answer, safe_edit

router = Router()

BONUS_COOLDOWN_HOURS = 24


def get_bonus_amount() -> int:
    try:
        from handlers.admin.settings import load_settings
        return int(load_settings().get("bonus_amount", 1000))
    except Exception:
        return 1000


@router.callback_query(F.data == "menu_help")
async def help_handler(call: CallbackQuery):
    name = call.from_user.full_name or call.from_user.username or "друг"
    try:
        await call.message.delete()
    except Exception:
        pass
    await safe_answer(call.message, render_text("help", name=name), reply_markup=help_keyboard())
    await call.answer()


@router.callback_query(F.data == "help_support")
async def help_support(call: CallbackQuery):
    name = call.from_user.full_name or call.from_user.username or "друг"
    await safe_edit(call.message, render_text("help_support", name=name), reply_markup=back_main_keyboard())
    await call.answer()


# Показываем команды как отдельную страницу
@router.callback_query(F.data == "help_commands")
async def help_commands(call: CallbackQuery):
    await safe_edit(call.message, render_text("help_commands"), reply_markup=back_main_keyboard())
    await call.answer()


@router.callback_query(F.data == "bonus")
async def bonus_callback(call: CallbackQuery):
    user = await get_user(call.from_user.id)
    name = call.from_user.full_name or call.from_user.username or "друг"
    bonus_amount = get_bonus_amount()

    now = datetime.utcnow()
    last_bonus = user.get("last_bonus")

    if last_bonus:
        try:
            last_time = datetime.fromisoformat(last_bonus)
            diff = now - last_time
            if diff < timedelta(hours=BONUS_COOLDOWN_HOURS):
                remaining = timedelta(hours=BONUS_COOLDOWN_HOURS) - diff
                hours   = int(remaining.total_seconds() // 3600)
                minutes = int((remaining.total_seconds() % 3600) // 60)
                # Всплывающее окно вместо редактирования сообщения
                await call.answer(
                    f"⏳ Бонус уже получен!\n\nСледующий через: {hours}ч {minutes}мин",
                    show_alert=True
                )
                return
        except Exception:
            pass

    new_balance = user["balance"] + bonus_amount
    await update_user(call.from_user.id, balance=new_balance, last_bonus=now.isoformat())
    await add_transaction(call.from_user.id, type_="bonus", amount=bonus_amount, comment="Ежедневный бонус")

    # Всплывающее окно с уведомлением о получении бонуса
    await call.answer(
        f"✅ Бонус получен!\n\n+{bonus_amount} монет на баланс 🎉\nБаланс: {new_balance} монет",
        show_alert=True
    )
