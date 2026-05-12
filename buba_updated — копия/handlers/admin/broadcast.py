"""
handlers/admin/broadcast.py

Два режима:
1. Простая рассылка  — просто текст всем
2. Рассылка с рекламой — текст + URL-кнопка с настраиваемым стилем

Стиль кнопки выбирается инлайн-кнопками (раскрашенные эмодзи + подпись).
style хранится в FSM и прикладывается к кнопке через параметр callback_data
(Telegram не поддерживает нативные цвета кнопок, но мы эмулируем через эмодзи в тексте кнопки).
"""
import asyncio
from aiogram import Router, F, Bot
from aiogram.types import (
    CallbackQuery, Message,
    InlineKeyboardMarkup, InlineKeyboardButton
)
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.filters import Filter

from config import ADMIN_IDS
from database import get_all_users, get_users_count
from keyboards import admin_broadcast_menu_keyboard, admin_bc_button_style_keyboard, admin_bc_confirm_keyboard

router = Router()

STYLE_EMOJI = {
    "primary": "🔵",
    "success": "🟢",
    "danger":  "🔴",
    "warning": "🟡",
    "default": "⚪️",
}


class IsAdmin(Filter):
    async def __call__(self, event) -> bool:
        uid = getattr(event.from_user, "id", None)
        return uid in ADMIN_IDS


class BroadcastState(StatesGroup):
    # Простая рассылка
    simple_text = State()
    simple_confirm = State()

    # Рекламная рассылка
    ads_text        = State()
    ads_url         = State()
    ads_btn_label   = State()
    ads_btn_style   = State()
    ads_confirm     = State()


# ── Меню рассылки ─────────────────────────────────────────────────────────────
@router.callback_query(IsAdmin(), F.data == "adm_broadcast_menu")
async def adm_broadcast_menu(call: CallbackQuery, state: FSMContext):
    await state.clear()
    await call.message.edit_text(
        "📢 <b>Рассылка</b>\n\nВыбери тип:",
        parse_mode="HTML",
        reply_markup=admin_broadcast_menu_keyboard()
    )
    await call.answer()


# ══════════════════════════════════════════════════════════════════════════════
#  ПРОСТАЯ РАССЫЛКА
# ══════════════════════════════════════════════════════════════════════════════

@router.callback_query(IsAdmin(), F.data == "adm_bc_simple")
async def adm_bc_simple_start(call: CallbackQuery, state: FSMContext):
    await state.set_state(BroadcastState.simple_text)
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="← Отмена", callback_data="adm_broadcast_menu")]
    ])
    await call.message.edit_text(
        "📝 <b>Простая рассылка</b>\n\nВведи текст сообщения (поддерживается HTML):",
        parse_mode="HTML", reply_markup=kb
    )
    await call.answer()


@router.message(IsAdmin(), BroadcastState.simple_text)
async def adm_bc_simple_text(message: Message, state: FSMContext):
    await state.update_data(text=message.html_text)
    await state.set_state(BroadcastState.simple_confirm)
    total = await get_users_count()
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text=f"✅ Отправить ({total} чел.)", callback_data="adm_bc_send_simple"),
            InlineKeyboardButton(text="❌ Отмена", callback_data="adm_broadcast_menu"),
        ]
    ])
    await message.answer(
        f"👀 <b>Предпросмотр:</b>\n\n{message.html_text}\n\n"
        f"━━━━━━━━━━━━━━━━━━━━━\nПолучателей: <b>{total}</b>",
        parse_mode="HTML", reply_markup=kb
    )


@router.callback_query(IsAdmin(), F.data == "adm_bc_send_simple")
async def adm_bc_send_simple(call: CallbackQuery, state: FSMContext, bot: Bot):
    data = await state.get_data()
    await state.clear()
    text = data.get("text", "")
    await _do_broadcast(call, bot, text, kb=None)


# ══════════════════════════════════════════════════════════════════════════════
#  РЕКЛАМНАЯ РАССЫЛКА
# ══════════════════════════════════════════════════════════════════════════════

@router.callback_query(IsAdmin(), F.data == "adm_bc_ads")
async def adm_bc_ads_start(call: CallbackQuery, state: FSMContext):
    await state.set_state(BroadcastState.ads_text)
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="← Отмена", callback_data="adm_broadcast_menu")]
    ])
    await call.message.edit_text(
        "📣 <b>Рассылка с рекламой</b>\n\n<b>Шаг 1/4</b> — Введи текст сообщения:",
        parse_mode="HTML", reply_markup=kb
    )
    await call.answer()


@router.message(IsAdmin(), BroadcastState.ads_text)
async def adm_bc_ads_text(message: Message, state: FSMContext):
    await state.update_data(text=message.html_text)
    await state.set_state(BroadcastState.ads_url)
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="← Отмена", callback_data="adm_broadcast_menu")]
    ])
    await message.answer(
        "📣 <b>Рассылка с рекламой</b>\n\n<b>Шаг 2/4</b> — Введи URL ссылки кнопки:",
        parse_mode="HTML", reply_markup=kb
    )


@router.message(IsAdmin(), BroadcastState.ads_url)
async def adm_bc_ads_url(message: Message, state: FSMContext):
    url = message.text.strip()
    if not url.startswith("http"):
        await message.answer("❌ Ссылка должна начинаться с http:// или https://")
        return
    await state.update_data(url=url)
    await state.set_state(BroadcastState.ads_btn_label)
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="← Отмена", callback_data="adm_broadcast_menu")]
    ])
    await message.answer(
        "📣 <b>Рассылка с рекламой</b>\n\n<b>Шаг 3/4</b> — Введи название кнопки:",
        parse_mode="HTML", reply_markup=kb
    )


@router.message(IsAdmin(), BroadcastState.ads_btn_label)
async def adm_bc_ads_label(message: Message, state: FSMContext):
    await state.update_data(btn_label=message.text.strip())
    await state.set_state(BroadcastState.ads_btn_style)
    await message.answer(
        "📣 <b>Рассылка с рекламой</b>\n\n<b>Шаг 4/4</b> — Выбери стиль кнопки:\n\n"
        "🔵 primary — синяя\n"
        "🟢 success — зелёная\n"
        "🔴 danger — красная\n"
        "🟡 warning — жёлтая\n"
        "⚪️ default — обычная",
        parse_mode="HTML",
        reply_markup=admin_bc_button_style_keyboard()
    )


@router.callback_query(IsAdmin(), F.data.startswith("adm_bc_style_"))
async def adm_bc_ads_style(call: CallbackQuery, state: FSMContext):
    style = call.data.replace("adm_bc_style_", "")
    await state.update_data(btn_style=style)
    await state.set_state(BroadcastState.ads_confirm)

    data = await state.get_data()
    total = await get_users_count()
    emoji = STYLE_EMOJI.get(style, "")

    # Предпросмотр кнопки — только название, без эмодзи (цвет задаётся через style)
    preview_kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=data['btn_label'], url=data["url"], style=style)],
    ])

    confirm_kb = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text=f"✅ Отправить ({total} чел.)", callback_data="adm_bc_send_confirm"),
            InlineKeyboardButton(text="❌ Отмена", callback_data="adm_broadcast_menu"),
        ]
    ])

    await call.message.edit_text(
        f"👀 <b>Предпросмотр рассылки:</b>\n\n"
        f"{data['text']}\n\n"
        f"━━━━━━━━━━━━━━━━━━━━━\n"
        f"Кнопка: <b>{data['btn_label']}</b> (стиль: {style})\n"
        f"Ссылка: {data['url']}\n"
        f"Получателей: <b>{total}</b>",
        parse_mode="HTML",
        reply_markup=confirm_kb
    )
    await call.answer()


@router.callback_query(IsAdmin(), F.data == "adm_bc_send_confirm")
async def adm_bc_send_ads(call: CallbackQuery, state: FSMContext, bot: Bot):
    data = await state.get_data()
    await state.clear()

    style = data.get("btn_style", "default")
    emoji = STYLE_EMOJI.get(style, "")
    btn_label = data.get("btn_label", "Перейти")
    url = data.get("url", "")
    text = data.get("text", "")

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=btn_label, url=url, style=style)]
    ])
    await _do_broadcast(call, bot, text, kb=kb)


# ══════════════════════════════════════════════════════════════════════════════
#  ОБЩАЯ ФУНКЦИЯ РАССЫЛКИ
# ══════════════════════════════════════════════════════════════════════════════

async def _do_broadcast(call: CallbackQuery, bot: Bot, text: str, kb):
    await call.message.edit_text("⏳ <b>Рассылка запущена...</b>", parse_mode="HTML")
    await call.answer()

    users = await get_all_users(limit=100000, offset=0)
    ok = 0
    fail = 0

    for u in users:
        try:
            await bot.send_message(u["user_id"], text, parse_mode="HTML", reply_markup=kb)
            ok += 1
        except Exception:
            fail += 1
        await asyncio.sleep(0.05)  # антифлуд

    kb_done = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="← Меню", callback_data="adm_menu")]
    ])
    try:
        await call.message.edit_text(
            f"✅ <b>Рассылка завершена</b>\n\n"
            f"├ Доставлено: <b>{ok}</b>\n"
            f"╰ Ошибок: <b>{fail}</b>",
            parse_mode="HTML", reply_markup=kb_done
        )
    except Exception:
        pass
