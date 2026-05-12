from aiogram import Router, F
from aiogram.types import CallbackQuery
from aiogram.filters import Filter

from config import ADMIN_IDS
from database import get_total_stats
from keyboards import admin_main_keyboard

router = Router()


def _get_all_admin_ids():
    try:
        from handlers.admin.settings import load_settings
        settings = load_settings()
        extra = settings.get("extra_admins", [])
        return list(set(ADMIN_IDS + extra))
    except Exception:
        return list(ADMIN_IDS)


class IsAdmin(Filter):
    async def __call__(self, event) -> bool:
        uid = getattr(event.from_user, "id", None)
        return uid in _get_all_admin_ids()


def _stats_text(stats: dict) -> str:
    return (
        "⚙️ <b>Админ панель</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━\n"
        f"👥 Пользователей: <b>{stats['users']}</b>\n"
        f"💰 Монет в системе: <b>{stats['total_balance']}</b>\n"
        f"💳 Всего пополнено: <b>{stats['total_deposited']}</b>\n"
        f"🎮 Игр сыграно: <b>{stats['total_games']}</b>\n"
        f"🔄 Оборот: <b>{stats['total_turnover']}</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━\n"
        "⬇️ Выбери раздел:"
    )


@router.callback_query(IsAdmin(), F.data == "adm_menu")
async def adm_menu_cb(call: CallbackQuery):
    stats = await get_total_stats()
    await call.message.answer(_stats_text(stats), parse_mode="HTML", reply_markup=admin_main_keyboard())
    await call.answer()


@router.callback_query(IsAdmin(), F.data == "adm_stats")
async def adm_stats(call: CallbackQuery):
    stats = await get_total_stats()
    text = (
        "📊 <b>Статистика</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━\n"
        f"👥 Всего пользователей: <b>{stats['users']}</b>\n"
        f"💰 Монет в системе: <b>{stats['total_balance']}</b>\n"
        f"💳 Всего пополнено: <b>{stats['total_deposited']}</b>\n"
        f"🎮 Игр сыграно: <b>{stats['total_games']}</b>\n"
        f"🔄 Общий оборот: <b>{stats['total_turnover']}</b>\n"
    )
    from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="← Меню", callback_data="adm_menu")]
    ])
    await call.message.edit_text(text, parse_mode="HTML", reply_markup=kb)
    await call.answer()


@router.callback_query(IsAdmin(), F.data == "adm_close")
async def adm_close(call: CallbackQuery):
    await call.message.delete()
    await call.answer()