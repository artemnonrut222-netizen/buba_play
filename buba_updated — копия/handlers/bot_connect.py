from aiogram import Router, F, Bot
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton

from keyboards import back_main_keyboard
from handlers.admin.sections_text import render_text, safe_answer

router = Router()

BACK_EMOJI = "5255703720078879038"

@router.callback_query(F.data == "menu_bot_connect")
async def bot_connect(call: CallbackQuery, bot: Bot):
    bot_info = await bot.get_me()
    bot_username = bot_info.username

    # Прямая ссылка для добавления бота с правами администратора
    add_admin_url = f"https://t.me/{bot_username}?startgroup=true&admin=change_info+delete_messages+restrict_members+invite_users+pin_messages+manage_topics+manage_video_chats"

    text = (
        "🤖 <b>Добавить бота в чат</b>\n\n"
        "Нажми кнопку ниже — выбери нужный чат, и бот сразу добавится как администратор! 🚀"
    )

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(
            text="➕ Добавить бота в чат",
            url=add_admin_url
        )],
        [InlineKeyboardButton(
            text=" Назад",
            callback_data="back_main",
            style="primary",
            icon_custom_emoji_id=BACK_EMOJI
        )],
    ])

    await safe_answer(call.message, text, reply_markup=kb)
    await call.answer()
