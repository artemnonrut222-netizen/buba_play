"""
handlers/admin/settings.py

Раздел "Настройки бота" в админ-панели:
  1. Управление админами (добавить/удалить по ID)
  2. Фото главного меню (кидаешь фотку → она встаёт как фон/превью главного меню)
  3. Чат логов игр (кидаешь ID чата → все игры пишутся туда)
  4. Чат вывода (кидаешь ID чата → все заявки на вывод пишутся туда)
  5. Чат пополнения (кидаешь ID чата → все пополнения пишутся туда)
"""
import json
import os

from aiogram import Router, F, Bot
from aiogram.types import CallbackQuery, Message, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.filters import Filter

from config import ADMIN_IDS
import database as db

router = Router()

# ── Путь к файлу с персистентными настройками ─────────────────────────────────
SETTINGS_FILE = "bot_settings.json"


def load_settings() -> dict:
    if os.path.exists(SETTINGS_FILE):
        try:
            with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {"extra_admins": [], "menu_photo_id": None, "log_chat_id": None,
            "deposit_chat_id": None, "withdraw_chat_id": None,
            "stars_rate": 0, "crypto_rate": 0, "min_withdraw": 0,
            "wd_stars_rate": 0, "wd_stars_min": 0,
            "wd_prgram_rate": 0, "wd_prgram_min": 0,
            "wd_usdt_rate": 0, "wd_usdt_min": 0,
            "task_reward": 100}


def save_settings(data: dict):
    with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def get_all_admin_ids() -> list[int]:
    """Базовые из config + дополнительные из файла настроек."""
    settings = load_settings()
    extra = settings.get("extra_admins", [])
    return list(set(ADMIN_IDS + extra))


class IsAdmin(Filter):
    async def __call__(self, event) -> bool:
        uid = getattr(event.from_user, "id", None)
        return uid in get_all_admin_ids()


class SettingsState(StatesGroup):
    waiting_admin_id        = State()   # ввод ID для добавления/удаления
    waiting_menu_photo      = State()   # ожидание фото для меню
    waiting_log_chat_id     = State()   # ввод ID чата логов игр
    waiting_deposit_chat_id = State()   # ввод ID чата пополнений
    waiting_withdraw_chat_id= State()   # ввод ID чата выводов
    waiting_stars_rate      = State()   # монет за 1 звезду
    waiting_crypto_rate     = State()   # монет за 1 USDT
    waiting_ref_regular     = State()   # бонус за обычного реферала
    waiting_ref_premium     = State()   # бонус за премиум реферала
    waiting_ref_tasks       = State()   # кол-во заданий для засчёта реферала (0-5)
    waiting_banner_photo    = State()   # ожидание баннера
    waiting_bonus_amount    = State()   # размер ежедневного бонуса
    waiting_task_reward     = State()   # оплата за выполнение задания


# ══════════════════════════════════════════════════════════════════════════════
#  ГЛАВНЫЙ ЭКРАН НАСТРОЕК
# ══════════════════════════════════════════════════════════════════════════════


# settings_main_keyboard перенесена в keyboards.py как admin_settings_keyboard() и разделённые версии




@router.callback_query(IsAdmin(), F.data == "adm_settings")
async def adm_settings_main(call: CallbackQuery, state: FSMContext):
    await state.clear()
    from keyboards import admin_settings_keyboard
    text = (
        "⚙️ <b>Настройки бота</b>\n\n"
        "Выбери раздел для настройки:"
    )
    await call.message.answer(text, parse_mode="HTML", reply_markup=admin_settings_keyboard())
    await call.answer()


# ── Раздел: Основное ──────────────────────────────────────────────────────────
@router.callback_query(IsAdmin(), F.data == "adm_set_section_main")
async def adm_section_main(call: CallbackQuery, state: FSMContext):
    from keyboards import admin_settings_main_keyboard
    s = load_settings()
    photo_set = "✅" if (s.get("banner_photo_id") or s.get("menu_photo_id")) else "❌"
    bonus = s.get("bonus_amount", 1000) or 1000
    task_reward = s.get("task_reward", 100) or 100
    admins_count = len(s.get("extra_admins", []))
    text = (
        "🛠 <b>Основное</b>\n\n"
        f"👮 Доп. админов: <b>{admins_count}</b>\n"
        f"🖼 Баннер: <b>{photo_set}</b>\n"
        f"🎁 Бонус: <b>{bonus} монет/день</b>\n"
        f"📋 Оплата за задание: <b>{task_reward} монет</b>\n\n"
        "Что настроить?"
    )
    await call.message.answer(text, parse_mode="HTML", reply_markup=admin_settings_main_keyboard())
    await call.answer()


# ── Раздел: Чаты ──────────────────────────────────────────────────────────────
@router.callback_query(IsAdmin(), F.data == "adm_set_section_chats")
async def adm_section_chats(call: CallbackQuery, state: FSMContext):
    from keyboards import admin_settings_chats_keyboard
    s = load_settings()
    def _v(k): return s.get(k) or "—"
    text = (
        "💬 <b>Чаты уведомлений</b>\n\n"
        f"🎮 Логи игр: <b>{_v('log_chat_id')}</b>\n"
        f"💳 Пополнения: <b>{_v('deposit_chat_id')}</b>\n"
        f"💸 Выводы: <b>{_v('withdraw_chat_id')}</b>\n\n"
        "Что настроить?"
    )
    await call.message.answer(text, parse_mode="HTML", reply_markup=admin_settings_chats_keyboard())
    await call.answer()


# ── Раздел: Пополнение ────────────────────────────────────────────────────────
@router.callback_query(IsAdmin(), F.data == "adm_set_section_deposit")
async def adm_section_deposit(call: CallbackQuery, state: FSMContext):
    from keyboards import admin_settings_deposit_keyboard
    s = load_settings()
    def _v(k): return s.get(k) or "—"
    text = (
        "💳 <b>Пополнение</b>\n\n"
        f"⭐ Stars: <b>{_v('stars_rate')} монет/звезду</b>\n"
        f"💎 USDT: <b>{_v('crypto_rate')} монет/USDT</b>\n\n"
        "Что настроить?"
    )
    await call.message.answer(text, parse_mode="HTML", reply_markup=admin_settings_deposit_keyboard())
    await call.answer()


# ── Раздел: Вывод ─────────────────────────────────────────────────────────────
@router.callback_query(IsAdmin(), F.data == "adm_set_section_withdraw")
async def adm_section_withdraw(call: CallbackQuery, state: FSMContext):
    from keyboards import admin_settings_withdraw_keyboard
    s = load_settings()
    def _v(k): return s.get(k) or "—"
    text = (
        "💸 <b>Вывод</b>\n\n"
        f"📌 Мин. сумма: <b>{_v('min_withdraw')} монет</b>\n"
        f"⭐ Stars: <b>{_v('wd_stars_rate')} мон → 1 Star | мин: {_v('wd_stars_min')}</b>\n"
        f"💚 PR Gram: <b>{_v('wd_prgram_rate')} мон → 1 | мин: {_v('wd_prgram_min')}</b>\n"
        f"💎 USDT: <b>{_v('wd_usdt_rate')} мон → 1 USDT | мин: {_v('wd_usdt_min')}</b>\n\n"
        "Что настроить?"
    )
    await call.message.answer(text, parse_mode="HTML", reply_markup=admin_settings_withdraw_keyboard())
    await call.answer()


# ── Раздел: Рефералы ──────────────────────────────────────────────────────────
@router.callback_query(IsAdmin(), F.data == "adm_set_section_ref")
async def adm_section_ref(call: CallbackQuery, state: FSMContext):
    from keyboards import admin_settings_ref_keyboard
    s = load_settings()
    def _v(k, d=0): return s.get(k, d) or d
    text = (
        "🔗 <b>Рефералы</b>\n\n"
        f"👤 Бонус обычный: <b>{_v('ref_bonus_regular', 2500)} монет</b>\n"
        f"💎 Бонус премиум: <b>{_v('ref_bonus_premium', 5000)} монет</b>\n"
        f"📋 Нужно заданий: <b>{_v('ref_tasks_required', 0)}</b>\n\n"
        "Что настроить?"
    )
    await call.message.answer(text, parse_mode="HTML", reply_markup=admin_settings_ref_keyboard())
    await call.answer()



# ══════════════════════════════════════════════════════════════════════════════
#  1. УПРАВЛЕНИЕ АДМИНАМИ
# ══════════════════════════════════════════════════════════════════════════════

def admins_keyboard(extra_admins: list[int]) -> InlineKeyboardMarkup:
    rows = []
    for aid in extra_admins:
        rows.append([InlineKeyboardButton(
            text=f"❌ Удалить {aid}",
            callback_data=f"adm_set_rm_admin_{aid}"
        )])
    rows.append([InlineKeyboardButton(text="➕ Добавить по ID", callback_data="adm_set_add_admin")])
    rows.append([InlineKeyboardButton(text="← Настройки", callback_data="adm_settings")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


@router.callback_query(IsAdmin(), F.data == "adm_set_admins")
async def adm_set_admins(call: CallbackQuery, state: FSMContext):
    await state.clear()
    settings = load_settings()
    extra = settings.get("extra_admins", [])
    base_list = "\n".join(f"  • <code>{aid}</code>" for aid in ADMIN_IDS) or "  (пусто)"
    extra_list = "\n".join(f"  • <code>{aid}</code>" for aid in extra) or "  (пусто)"
    text = (
        "👮 <b>Управление админами</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━\n"
        f"<b>Базовые (config.py):</b>\n{base_list}\n\n"
        f"<b>Дополнительные:</b>\n{extra_list}\n"
        "━━━━━━━━━━━━━━━━━━━━━"
    )
    await call.message.answer(text, parse_mode="HTML", reply_markup=admins_keyboard(extra))
    await call.answer()


@router.callback_query(IsAdmin(), F.data == "adm_set_add_admin")
async def adm_set_add_admin_prompt(call: CallbackQuery, state: FSMContext):
    await state.set_state(SettingsState.waiting_admin_id)
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="← Отмена", callback_data="adm_set_admins")]
    ])
    await call.message.answer(
        "👮 Введи <b>Telegram ID</b> нового админа (только цифры):",
        parse_mode="HTML", reply_markup=kb
    )
    await call.answer()


@router.message(IsAdmin(), SettingsState.waiting_admin_id)
async def adm_set_admin_id_input(message: Message, state: FSMContext):
    raw = message.text.strip()
    if not raw.lstrip("-").isdigit():
        await message.answer("❌ Введи корректный числовой ID.")
        return
    new_id = int(raw)
    settings = load_settings()
    extra = settings.get("extra_admins", [])
    if new_id in ADMIN_IDS or new_id in extra:
        await message.answer(f"⚠️ ID <code>{new_id}</code> уже является админом.", parse_mode="HTML")
    else:
        extra.append(new_id)
        settings["extra_admins"] = extra
        save_settings(settings)
        await message.answer(f"✅ Админ <code>{new_id}</code> добавлен.", parse_mode="HTML")
    await state.clear()
    # Показываем обновлённый список
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="← К управлению", callback_data="adm_set_admins")]
    ])
    await message.answer("Выбери действие:", reply_markup=kb)


@router.callback_query(IsAdmin(), F.data.startswith("adm_set_rm_admin_"))
async def adm_set_rm_admin(call: CallbackQuery):
    target_id = int(call.data.replace("adm_set_rm_admin_", ""))
    settings = load_settings()
    extra = settings.get("extra_admins", [])
    if target_id in extra:
        extra.remove(target_id)
        settings["extra_admins"] = extra
        save_settings(settings)
        await call.answer(f"✅ Админ {target_id} удалён", show_alert=True)
    else:
        await call.answer("⚠️ Не найден в дополнительных", show_alert=True)
    # Обновляем список
    extra_list = "\n".join(f"  • <code>{aid}</code>" for aid in extra) or "  (пусто)"
    base_list = "\n".join(f"  • <code>{aid}</code>" for aid in ADMIN_IDS) or "  (пусто)"
    text = (
        "👮 <b>Управление админами</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━\n"
        f"<b>Базовые (config.py):</b>\n{base_list}\n\n"
        f"<b>Дополнительные:</b>\n{extra_list}\n"
        "━━━━━━━━━━━━━━━━━━━━━"
    )
    await call.message.edit_text(text, parse_mode="HTML", reply_markup=admins_keyboard(extra))


# ══════════════════════════════════════════════════════════════════════════════
#  2. ФОТО ГЛАВНОГО МЕНЮ
# ══════════════════════════════════════════════════════════════════════════════

@router.callback_query(IsAdmin(), F.data == "adm_set_photo")
async def adm_set_photo_prompt(call: CallbackQuery, state: FSMContext):
    await state.set_state(SettingsState.waiting_menu_photo)
    settings = load_settings()
    current = settings.get("menu_photo_id")
    status = f"Текущее фото: <code>{current[:20]}…</code>" if current else "Фото ещё не задано."
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🗑 Удалить фото", callback_data="adm_set_photo_del")] if current else [],
        [InlineKeyboardButton(text="← Отмена", callback_data="adm_settings")],
    ])
    await call.message.answer(
        f"🖼 <b>Фото главного меню</b>\n\n{status}\n\nОтправь фотографию — она будет показываться в главном меню бота.",
        parse_mode="HTML", reply_markup=kb
    )
    await call.answer()


@router.message(IsAdmin(), SettingsState.waiting_menu_photo, F.photo)
async def adm_set_photo_receive(message: Message, state: FSMContext):
    photo_id = message.photo[-1].file_id
    settings = load_settings()
    settings["menu_photo_id"] = photo_id
    save_settings(settings)
    await state.clear()
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="← Настройки", callback_data="adm_settings")]
    ])
    await message.answer("✅ Фото главного меню обновлено!", reply_markup=kb)


@router.message(IsAdmin(), SettingsState.waiting_menu_photo)
async def adm_set_photo_wrong(message: Message):
    await message.answer("⚠️ Отправь именно фотографию (не файл, не стикер).")


@router.callback_query(IsAdmin(), F.data == "adm_set_photo_del")
async def adm_set_photo_delete(call: CallbackQuery, state: FSMContext):
    await state.clear()
    settings = load_settings()
    settings["menu_photo_id"] = None
    save_settings(settings)
    await call.answer("🗑 Фото удалено", show_alert=True)
    await call.message.edit_text(
        "🖼 Фото главного меню удалено.",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="← Настройки", callback_data="adm_settings")]
        ])
    )


# ══════════════════════════════════════════════════════════════════════════════
#  3. ЧАТ ЛОГОВ ИГР
# ══════════════════════════════════════════════════════════════════════════════

@router.callback_query(IsAdmin(), F.data == "adm_set_logchat")
async def adm_set_logchat_prompt(call: CallbackQuery, state: FSMContext):
    await state.set_state(SettingsState.waiting_log_chat_id)
    settings = load_settings()
    current = settings.get("log_chat_id") or "не задан"
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🗑 Убрать чат", callback_data="adm_set_logchat_del")],
        [InlineKeyboardButton(text="← Отмена", callback_data="adm_settings")],
    ])
    await call.message.answer(
        f"💬 <b>Чат логов игр</b>\n\n"
        f"Текущий ID чата: <b>{current}</b>\n\n"
        "Отправь <b>ID чата</b> (например: <code>-1001234567890</code>).\n"
        "⚠️ Бот должен быть добавлен в этот чат как администратор.",
        parse_mode="HTML", reply_markup=kb
    )
    await call.answer()


@router.message(IsAdmin(), SettingsState.waiting_log_chat_id)
async def adm_set_logchat_input(message: Message, state: FSMContext, bot: Bot):
    raw = message.text.strip()
    if not raw.lstrip("-").isdigit():
        await message.answer("❌ Введи корректный числовой ID чата (например: -1001234567890).")
        return
    chat_id = int(raw)
    # Проверяем доступность
    try:
        await bot.send_message(chat_id, "✅ Этот чат теперь используется для логов игр бота.")
    except Exception as e:
        await message.answer(
            f"❌ Не удалось отправить сообщение в чат <code>{chat_id}</code>.\n"
            f"Убедись что бот добавлен туда как администратор.\n\nОшибка: <code>{e}</code>",
            parse_mode="HTML"
        )
        return
    settings = load_settings()
    settings["log_chat_id"] = chat_id
    save_settings(settings)
    await state.clear()
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="← Настройки", callback_data="adm_settings")]
    ])
    await message.answer(f"✅ Чат логов игр установлен: <code>{chat_id}</code>", parse_mode="HTML", reply_markup=kb)


@router.callback_query(IsAdmin(), F.data == "adm_set_logchat_del")
async def adm_set_logchat_delete(call: CallbackQuery, state: FSMContext):
    await state.clear()
    settings = load_settings()
    settings["log_chat_id"] = None
    save_settings(settings)
    await call.answer("🗑 Чат логов убран", show_alert=True)
    await call.message.edit_text(
        "💬 Чат логов игр удалён.",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="← Настройки", callback_data="adm_settings")]
        ])
    )


# ══════════════════════════════════════════════════════════════════════════════
#  4. ЧАТ ПОПОЛНЕНИЙ
# ══════════════════════════════════════════════════════════════════════════════

@router.callback_query(IsAdmin(), F.data == "adm_set_depositchat")
async def adm_set_depositchat_prompt(call: CallbackQuery, state: FSMContext):
    await state.set_state(SettingsState.waiting_deposit_chat_id)
    settings = load_settings()
    current = settings.get("deposit_chat_id") or "не задан"
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🗑 Убрать чат", callback_data="adm_set_depositchat_del")],
        [InlineKeyboardButton(text="← Отмена", callback_data="adm_settings")],
    ])
    await call.message.answer(
        f"💳 <b>Чат пополнений</b>\n\n"
        f"Текущий ID чата: <b>{current}</b>\n\n"
        "Отправь <b>ID чата</b> (например: <code>-1001234567890</code>).\n"
        "⚠️ Бот должен быть добавлен в этот чат как администратор.",
        parse_mode="HTML", reply_markup=kb
    )
    await call.answer()


@router.message(IsAdmin(), SettingsState.waiting_deposit_chat_id)
async def adm_set_depositchat_input(message: Message, state: FSMContext, bot: Bot):
    raw = message.text.strip()
    if not raw.lstrip("-").isdigit():
        await message.answer("❌ Введи корректный числовой ID чата (например: -1001234567890).")
        return
    chat_id = int(raw)
    try:
        await bot.send_message(chat_id, "✅ Этот чат теперь используется для логов пополнений бота.")
    except Exception as e:
        await message.answer(
            f"❌ Не удалось отправить сообщение в чат <code>{chat_id}</code>.\n"
            f"Убедись что бот добавлен туда как администратор.\n\nОшибка: <code>{e}</code>",
            parse_mode="HTML"
        )
        return
    settings = load_settings()
    settings["deposit_chat_id"] = chat_id
    save_settings(settings)
    await state.clear()
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="← Настройки", callback_data="adm_settings")]
    ])
    await message.answer(f"✅ Чат пополнений установлен: <code>{chat_id}</code>", parse_mode="HTML", reply_markup=kb)


@router.callback_query(IsAdmin(), F.data == "adm_set_depositchat_del")
async def adm_set_depositchat_delete(call: CallbackQuery, state: FSMContext):
    await state.clear()
    settings = load_settings()
    settings["deposit_chat_id"] = None
    save_settings(settings)
    await call.answer("🗑 Чат пополнений убран", show_alert=True)
    await call.message.edit_text(
        "💳 Чат пополнений удалён.",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="← Настройки", callback_data="adm_settings")]
        ])
    )


# ══════════════════════════════════════════════════════════════════════════════
#  5. ЧАТ ВЫВОДОВ
# ══════════════════════════════════════════════════════════════════════════════

@router.callback_query(IsAdmin(), F.data == "adm_set_withdrawchat")
async def adm_set_withdrawchat_prompt(call: CallbackQuery, state: FSMContext):
    await state.set_state(SettingsState.waiting_withdraw_chat_id)
    settings = load_settings()
    current = settings.get("withdraw_chat_id") or "не задан"
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🗑 Убрать чат", callback_data="adm_set_withdrawchat_del")],
        [InlineKeyboardButton(text="← Отмена", callback_data="adm_settings")],
    ])
    await call.message.answer(
        f"💸 <b>Чат выводов</b>\n\n"
        f"Текущий ID чата: <b>{current}</b>\n\n"
        "Отправь <b>ID чата</b> (например: <code>-1001234567890</code>).\n"
        "⚠️ Бот должен быть добавлен в этот чат как администратор.",
        parse_mode="HTML", reply_markup=kb
    )
    await call.answer()


@router.message(IsAdmin(), SettingsState.waiting_withdraw_chat_id)
async def adm_set_withdrawchat_input(message: Message, state: FSMContext, bot: Bot):
    raw = message.text.strip()
    if not raw.lstrip("-").isdigit():
        await message.answer("❌ Введи корректный числовой ID чата (например: -1001234567890).")
        return
    chat_id = int(raw)
    try:
        await bot.send_message(chat_id, "✅ Этот чат теперь используется для логов выводов бота.")
    except Exception as e:
        await message.answer(
            f"❌ Не удалось отправить сообщение в чат <code>{chat_id}</code>.\n"
            f"Убедись что бот добавлен туда как администратор.\n\nОшибка: <code>{e}</code>",
            parse_mode="HTML"
        )
        return
    settings = load_settings()
    settings["withdraw_chat_id"] = chat_id
    save_settings(settings)
    await state.clear()
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="← Настройки", callback_data="adm_settings")]
    ])
    await message.answer(f"✅ Чат выводов установлен: <code>{chat_id}</code>", parse_mode="HTML", reply_markup=kb)


@router.callback_query(IsAdmin(), F.data == "adm_set_withdrawchat_del")
async def adm_set_withdrawchat_delete(call: CallbackQuery, state: FSMContext):
    await state.clear()
    settings = load_settings()
    settings["withdraw_chat_id"] = None
    save_settings(settings)
    await call.answer("🗑 Чат выводов убран", show_alert=True)
    await call.message.edit_text(
        "💸 Чат выводов удалён.",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="← Настройки", callback_data="adm_settings")]
        ])
    )


# ══════════════════════════════════════════════════════════════════════════════
#  6. КУРС ЗВЁЗД
# ══════════════════════════════════════════════════════════════════════════════

@router.callback_query(IsAdmin(), F.data == "adm_set_stars_rate")
async def adm_set_stars_rate_prompt(call: CallbackQuery, state: FSMContext):
    await state.set_state(SettingsState.waiting_stars_rate)
    settings = load_settings()
    current = settings.get("stars_rate") or "не задан"
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="← Отмена", callback_data="adm_settings")]
    ])
    await call.message.answer(
        f"⭐ <b>Курс звёзд</b>\n\n"
        f"Текущий курс: <b>{current} монет за 1 ⭐</b>\n\n"
        "Введи новое значение — сколько монет даётся за 1 звезду (целое число):",
        parse_mode="HTML", reply_markup=kb
    )
    await call.answer()


@router.message(IsAdmin(), SettingsState.waiting_stars_rate)
async def adm_set_stars_rate_input(message: Message, state: FSMContext):
    raw = message.text.strip()
    if not raw.isdigit() or int(raw) < 1:
        await message.answer("❌ Введи целое число больше 0.")
        return
    rate = int(raw)
    settings = load_settings()
    settings["stars_rate"] = rate
    save_settings(settings)
    await state.clear()
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="← Настройки", callback_data="adm_settings")]
    ])
    await message.answer(f"✅ Курс звёзд установлен: <b>{rate} монет за 1 ⭐</b>", parse_mode="HTML", reply_markup=kb)


# ══════════════════════════════════════════════════════════════════════════════
#  7. КУРС КРИПТО (USDT)
# ══════════════════════════════════════════════════════════════════════════════

@router.callback_query(IsAdmin(), F.data == "adm_set_crypto_rate")
async def adm_set_crypto_rate_prompt(call: CallbackQuery, state: FSMContext):
    await state.set_state(SettingsState.waiting_crypto_rate)
    settings = load_settings()
    current = settings.get("crypto_rate") or "не задан"
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="← Отмена", callback_data="adm_settings")]
    ])
    await call.message.answer(
        f"💎 <b>Курс крипто (USDT)</b>\n\n"
        f"Текущий курс: <b>{current} монет за 1 USDT</b>\n\n"
        "Введи новое значение — сколько монет даётся за 1 USDT (целое число):",
        parse_mode="HTML", reply_markup=kb
    )
    await call.answer()


@router.message(IsAdmin(), SettingsState.waiting_crypto_rate)
async def adm_set_crypto_rate_input(message: Message, state: FSMContext):
    raw = message.text.strip()
    if not raw.isdigit() or int(raw) < 1:
        await message.answer("❌ Введи целое число больше 0.")
        return
    rate = int(raw)
    settings = load_settings()
    settings["crypto_rate"] = rate
    save_settings(settings)
    await state.clear()
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="← Настройки", callback_data="adm_settings")]
    ])
    await message.answer(f"✅ Курс крипто установлен: <b>{rate} монет за 1 USDT</b>", parse_mode="HTML", reply_markup=kb)

# ══════════════════════════════════════════════════════════════════════════════
#  8. ОПЛАТА ЗА РЕФЕРАЛА
# ══════════════════════════════════════════════════════════════════════════════

def ref_bonus_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="👤 Обычный реферал", callback_data="adm_set_ref_regular")],
        [InlineKeyboardButton(text="💎 Премиум реферал", callback_data="adm_set_ref_premium")],
        [InlineKeyboardButton(text="← Настройки", callback_data="adm_settings")],
    ])


@router.callback_query(IsAdmin(), F.data == "adm_set_ref_bonus")
async def adm_set_ref_bonus(call: CallbackQuery, state: FSMContext):
    await state.clear()
    settings = load_settings()
    regular = settings.get("ref_bonus_regular", 2500)
    premium = settings.get("ref_bonus_premium", 5000)
    await call.message.answer(
        f"🔗 <b>Оплата за реферала</b>\n\n"
        f"👤 Обычный реферал: <b>{regular} монет</b>\n"
        f"💎 Премиум реферал: <b>{premium} монет</b>\n\n"
        "Выбери что хочешь изменить:",
        parse_mode="HTML",
        reply_markup=ref_bonus_keyboard()
    )
    await call.answer()


@router.callback_query(IsAdmin(), F.data == "adm_set_ref_regular")
async def adm_set_ref_regular_prompt(call: CallbackQuery, state: FSMContext):
    await state.set_state(SettingsState.waiting_ref_regular)
    settings = load_settings()
    current = settings.get("ref_bonus_regular", 2500)
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="← Отмена", callback_data="adm_set_ref_bonus")]
    ])
    await call.message.answer(
        f"👤 <b>Бонус за обычного реферала</b>\n\n"
        f"Текущий: <b>{current} монет</b>\n\n"
        "Введи новое значение (целое число):",
        parse_mode="HTML", reply_markup=kb
    )
    await call.answer()


@router.message(IsAdmin(), SettingsState.waiting_ref_regular)
async def adm_set_ref_regular_input(message: Message, state: FSMContext):
    raw = message.text.strip()
    if not raw.isdigit() or int(raw) < 0:
        await message.answer("❌ Введи целое число 0 или больше.")
        return
    value = int(raw)
    settings = load_settings()
    settings["ref_bonus_regular"] = value
    save_settings(settings)
    await state.clear()
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="← Оплата за реферала", callback_data="adm_set_ref_bonus")]
    ])
    await message.answer(f"✅ Бонус за обычного реферала: <b>{value} монет</b>", parse_mode="HTML", reply_markup=kb)


@router.callback_query(IsAdmin(), F.data == "adm_set_ref_premium")
async def adm_set_ref_premium_prompt(call: CallbackQuery, state: FSMContext):
    await state.set_state(SettingsState.waiting_ref_premium)
    settings = load_settings()
    current = settings.get("ref_bonus_premium", 5000)
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="← Отмена", callback_data="adm_set_ref_bonus")]
    ])
    await call.message.answer(
        f"💎 <b>Бонус за премиум реферала</b>\n\n"
        f"Текущий: <b>{current} монет</b>\n\n"
        "Введи новое значение (целое число):",
        parse_mode="HTML", reply_markup=kb
    )
    await call.answer()


@router.message(IsAdmin(), SettingsState.waiting_ref_premium)
async def adm_set_ref_premium_input(message: Message, state: FSMContext):
    raw = message.text.strip()
    if not raw.isdigit() or int(raw) < 0:
        await message.answer("❌ Введи целое число 0 или больше.")
        return
    value = int(raw)
    settings = load_settings()
    settings["ref_bonus_premium"] = value
    save_settings(settings)
    await state.clear()
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="← Оплата за реферала", callback_data="adm_set_ref_bonus")]
    ])
    await message.answer(f"✅ Бонус за премиум реферала: <b>{value} монет</b>", parse_mode="HTML", reply_markup=kb)


# ══════════════════════════════════════════════════════════════════════════════
#  9. БАННЕР МЕНЮ (заменяет «Фото главного меню»)
# ══════════════════════════════════════════════════════════════════════════════

@router.callback_query(IsAdmin(), F.data == "adm_set_banner")
async def adm_set_banner_prompt(call: CallbackQuery, state: FSMContext):
    await state.set_state(SettingsState.waiting_banner_photo)
    settings = load_settings()
    current = settings.get("banner_photo_id") or settings.get("menu_photo_id")
    status = f"Баннер задан ✅" if current else "Баннер не задан ❌"
    kb = InlineKeyboardMarkup(inline_keyboard=[
        *([[InlineKeyboardButton(text="🗑 Удалить баннер", callback_data="adm_set_banner_del")]] if current else []),
        [InlineKeyboardButton(text="← Отмена", callback_data="adm_settings")],
    ])
    await call.message.answer(
        f"🖼 <b>Баннер меню</b>\n\n{status}\n\n"
        "Отправь фотографию — она будет отображаться:\n"
        "• В главном меню (/start)\n"
        "• В профиле\n"
        "• В других разделах бота",
        parse_mode="HTML", reply_markup=kb
    )
    await call.answer()


@router.message(IsAdmin(), SettingsState.waiting_banner_photo, F.photo)
async def adm_set_banner_receive(message: Message, state: FSMContext):
    photo_id = message.photo[-1].file_id
    settings = load_settings()
    settings["banner_photo_id"] = photo_id
    settings["menu_photo_id"] = photo_id  # обратная совместимость
    save_settings(settings)
    await state.clear()
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="← Настройки", callback_data="adm_settings")]
    ])
    await message.answer_photo(
        photo=photo_id,
        caption="✅ Баннер обновлён! Теперь он отображается везде в боте.",
        reply_markup=kb
    )


@router.message(IsAdmin(), SettingsState.waiting_banner_photo)
async def adm_set_banner_wrong(message: Message):
    await message.answer("⚠️ Отправь именно фотографию (не файл, не стикер).")


@router.callback_query(IsAdmin(), F.data == "adm_set_banner_del")
async def adm_set_banner_delete(call: CallbackQuery, state: FSMContext):
    await state.clear()
    settings = load_settings()
    settings["banner_photo_id"] = None
    settings["menu_photo_id"] = None
    save_settings(settings)
    await call.answer("🗑 Баннер удалён", show_alert=True)
    await call.message.edit_text(
        "🖼 Баннер меню удалён.",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="← Настройки", callback_data="adm_settings")]
        ])
    )


# ══════════════════════════════════════════════════════════════════════════════
#  10. УСЛОВИЯ РЕФКИ — кол-во заданий для засчёта (0–5)
# ══════════════════════════════════════════════════════════════════════════════

def ref_tasks_keyboard(current: int) -> InlineKeyboardMarkup:
    """Кнопки 0–5 для выбора минимума заданий."""
    buttons = []
    row = []
    for i in range(6):
        label = f"{'✅ ' if i == current else ''}{i} заданий" if i > 0 else f"{'✅ ' if i == current else ''}Без условий"
        row.append(InlineKeyboardButton(text=label, callback_data=f"adm_ref_tasks_set_{i}"))
        if len(row) == 3:
            buttons.append(row)
            row = []
    if row:
        buttons.append(row)
    buttons.append([InlineKeyboardButton(text="← Настройки", callback_data="adm_settings")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


@router.callback_query(IsAdmin(), F.data == "adm_set_ref_tasks")
async def adm_set_ref_tasks(call: CallbackQuery, state: FSMContext):
    await state.clear()
    settings = load_settings()
    current = settings.get("ref_tasks_required", 0)
    required = settings.get("ref_tasks_required", 0)
    text = (
        "📋 <b>Условия рефки</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━\n"
        f"Текущее условие: реферал должен выполнить <b>{required}</b> заданий\n"
        "для того чтобы реферер получил бонус.\n\n"
        "Выбери минимальное кол-во заданий:"
    )
    await call.message.answer(text, parse_mode="HTML", reply_markup=ref_tasks_keyboard(current))
    await call.answer()


@router.callback_query(IsAdmin(), F.data.startswith("adm_ref_tasks_set_"))
async def adm_ref_tasks_set(call: CallbackQuery):
    value = int(call.data.replace("adm_ref_tasks_set_", ""))
    settings = load_settings()
    settings["ref_tasks_required"] = value
    save_settings(settings)
    label = "без условий (сразу)" if value == 0 else f"{value} заданий"
    await call.answer(f"✅ Условие рефки: {label}", show_alert=True)
    await call.message.edit_reply_markup(reply_markup=ref_tasks_keyboard(value))


# ══════════════════════════════════════════════════════════════════════════════
#  11. РАЗМЕР ЕЖЕДНЕВНОГО БОНУСА
# ══════════════════════════════════════════════════════════════════════════════

@router.callback_query(IsAdmin(), F.data == "adm_set_bonus_amount")
async def adm_set_bonus_amount_prompt(call: CallbackQuery, state: FSMContext):
    await state.set_state(SettingsState.waiting_bonus_amount)
    settings = load_settings()
    current = settings.get("bonus_amount", 1000)
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="← Отмена", callback_data="adm_settings")]
    ])
    await call.message.answer(
        f"🎁 <b>Ежедневный бонус</b>\n\n"
        f"Текущий размер: <b>{current} монет</b>\n\n"
        "Введи новое значение (целое число больше 0):",
        parse_mode="HTML", reply_markup=kb
    )
    await call.answer()


@router.message(IsAdmin(), SettingsState.waiting_bonus_amount)
async def adm_set_bonus_amount_input(message: Message, state: FSMContext):
    raw = message.text.strip()
    if not raw.isdigit() or int(raw) < 1:
        await message.answer("❌ Введи целое число больше 0.")
        return
    value = int(raw)
    settings = load_settings()
    settings["bonus_amount"] = value
    save_settings(settings)
    await state.clear()
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="← Настройки", callback_data="adm_settings")]
    ])
    await message.answer(
        f"✅ Ежедневный бонус установлен: <b>{value} монет</b>",
        parse_mode="HTML", reply_markup=kb
    )


@router.callback_query(IsAdmin(), F.data == "adm_set_task_reward")
async def adm_set_task_reward_prompt(call: CallbackQuery, state: FSMContext):
    await state.set_state(SettingsState.waiting_task_reward)
    settings = load_settings()
    current = settings.get("task_reward", 100)
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="← Отмена", callback_data="adm_set_section_main")]
    ])
    await call.message.answer(
        f"📋 <b>Оплата за выполнение задания</b>\n\n"
        f"Текущий размер: <b>{current} монет</b>\n\n"
        "Введи новое значение — сколько монет получает пользователь за каждое выполненное задание (целое число больше 0):",
        parse_mode="HTML", reply_markup=kb
    )
    await call.answer()


@router.message(IsAdmin(), SettingsState.waiting_task_reward)
async def adm_set_task_reward_input(message: Message, state: FSMContext):
    raw = message.text.strip()
    if not raw.isdigit() or int(raw) < 1:
        await message.answer("❌ Введи целое число больше 0.")
        return
    value = int(raw)
    settings = load_settings()
    settings["task_reward"] = value
    save_settings(settings)
    await state.clear()
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="← Основное", callback_data="adm_set_section_main")]
    ])
    await message.answer(
        f"✅ Оплата за задание установлена: <b>{value} монет</b>",
        parse_mode="HTML", reply_markup=kb
    )


# ══════════════════════════════════════════════════════════════════════════════
#  ЗАГЛУШКА ДЛЯ РАЗДЕЛИТЕЛЕЙ (adm_noop)
# ══════════════════════════════════════════════════════════════════════════════

@router.callback_query(IsAdmin(), F.data == "adm_noop")
async def adm_noop(call: CallbackQuery):
    await call.answer()


# ══════════════════════════════════════════════════════════════════════════════
#  МИНИМАЛЬНАЯ СУММА ВЫВОДА (общая)
# ══════════════════════════════════════════════════════════════════════════════

class _WdMinState(StatesGroup):
    waiting_min_withdraw  = State()
    waiting_wd_stars_rate = State()
    waiting_wd_stars_min  = State()
    waiting_wd_prgram_rate= State()
    waiting_wd_prgram_min = State()
    waiting_wd_usdt_rate  = State()
    waiting_wd_usdt_min   = State()


def _wd_back_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="← Настройки", callback_data="adm_settings")]
    ])


@router.callback_query(IsAdmin(), F.data == "adm_set_min_withdraw")
async def adm_set_min_withdraw_prompt(call: CallbackQuery, state: FSMContext):
    await state.set_state(_WdMinState.waiting_min_withdraw)
    s = load_settings()
    cur = s.get("min_withdraw", 0) or "не задан"
    await call.message.answer(
        f"📌 <b>Минимальная сумма вывода</b>\n\n"
        f"Текущая: <b>{cur} монет</b>\n\n"
        "Введи минимальную сумму монет (0 = без ограничений):",
        parse_mode="HTML", reply_markup=_wd_back_kb()
    )
    await call.answer()


@router.message(IsAdmin(), _WdMinState.waiting_min_withdraw)
async def adm_set_min_withdraw_input(message: Message, state: FSMContext):
    raw = message.text.strip()
    if not raw.isdigit():
        await message.answer("❌ Введи целое число (0 или больше).")
        return
    v = int(raw)
    s = load_settings(); s["min_withdraw"] = v; save_settings(s)
    await state.clear()
    await message.answer(f"✅ Мин. сумма вывода: <b>{v} монет</b>", parse_mode="HTML", reply_markup=_wd_back_kb())


# ── Курс Stars на вывод ───────────────────────────────────────────────────────

@router.callback_query(IsAdmin(), F.data == "adm_set_wd_stars_rate")
async def adm_set_wd_stars_rate_prompt(call: CallbackQuery, state: FSMContext):
    await state.set_state(_WdMinState.waiting_wd_stars_rate)
    s = load_settings(); cur = s.get("wd_stars_rate", 0) or "не задан"
    await call.message.answer(
        f"⭐ <b>Курс Stars на вывод</b>\n\n"
        f"Текущий: <b>{cur} монет → 1 Stars</b>\n\n"
        "Введи сколько монет нужно для получения 1 Star (целое число):",
        parse_mode="HTML", reply_markup=_wd_back_kb()
    )
    await call.answer()


@router.message(IsAdmin(), _WdMinState.waiting_wd_stars_rate)
async def adm_set_wd_stars_rate_input(message: Message, state: FSMContext):
    raw = message.text.strip()
    if not raw.isdigit() or int(raw) < 1:
        await message.answer("❌ Введи целое число больше 0.")
        return
    v = int(raw); s = load_settings(); s["wd_stars_rate"] = v; save_settings(s)
    await state.clear()
    await message.answer(f"✅ Курс вывода Stars: <b>{v} монет → 1 ⭐</b>", parse_mode="HTML", reply_markup=_wd_back_kb())


# ── Мин. Stars на вывод ───────────────────────────────────────────────────────

@router.callback_query(IsAdmin(), F.data == "adm_set_wd_stars_min")
async def adm_set_wd_stars_min_prompt(call: CallbackQuery, state: FSMContext):
    await state.set_state(_WdMinState.waiting_wd_stars_min)
    s = load_settings(); cur = s.get("wd_stars_min", 0) or "не задан"
    await call.message.answer(
        f"⭐ <b>Минимальная сумма вывода через Stars</b>\n\n"
        f"Текущая: <b>{cur} монет</b>\n\n"
        "Введи минимум монет (0 = использовать общий мин. вывод):",
        parse_mode="HTML", reply_markup=_wd_back_kb()
    )
    await call.answer()


@router.message(IsAdmin(), _WdMinState.waiting_wd_stars_min)
async def adm_set_wd_stars_min_input(message: Message, state: FSMContext):
    raw = message.text.strip()
    if not raw.isdigit():
        await message.answer("❌ Введи целое число (0 или больше).")
        return
    v = int(raw); s = load_settings(); s["wd_stars_min"] = v; save_settings(s)
    await state.clear()
    await message.answer(f"✅ Мин. вывод Stars: <b>{v} монет</b>", parse_mode="HTML", reply_markup=_wd_back_kb())


# ── Курс PR Gram на вывод ─────────────────────────────────────────────────────

@router.callback_query(IsAdmin(), F.data == "adm_set_wd_prgram_rate")
async def adm_set_wd_prgram_rate_prompt(call: CallbackQuery, state: FSMContext):
    await state.set_state(_WdMinState.waiting_wd_prgram_rate)
    s = load_settings(); cur = s.get("wd_prgram_rate", 0) or "не задан"
    await call.message.answer(
        f"💚 <b>Курс PR Gram на вывод</b>\n\n"
        f"Текущий: <b>{cur} монет → 1 PR Gram</b>\n\n"
        "Введи сколько монет нужно для получения 1 PR Gram (целое число):",
        parse_mode="HTML", reply_markup=_wd_back_kb()
    )
    await call.answer()


@router.message(IsAdmin(), _WdMinState.waiting_wd_prgram_rate)
async def adm_set_wd_prgram_rate_input(message: Message, state: FSMContext):
    raw = message.text.strip()
    if not raw.isdigit() or int(raw) < 1:
        await message.answer("❌ Введи целое число больше 0.")
        return
    v = int(raw); s = load_settings(); s["wd_prgram_rate"] = v; save_settings(s)
    await state.clear()
    await message.answer(f"✅ Курс вывода PR Gram: <b>{v} монет → 1 PR Gram</b>", parse_mode="HTML", reply_markup=_wd_back_kb())


# ── Мин. PR Gram на вывод ─────────────────────────────────────────────────────

@router.callback_query(IsAdmin(), F.data == "adm_set_wd_prgram_min")
async def adm_set_wd_prgram_min_prompt(call: CallbackQuery, state: FSMContext):
    await state.set_state(_WdMinState.waiting_wd_prgram_min)
    s = load_settings(); cur = s.get("wd_prgram_min", 0) or "не задан"
    await call.message.answer(
        f"💚 <b>Минимальная сумма вывода через PR Gram</b>\n\n"
        f"Текущая: <b>{cur} монет</b>\n\n"
        "Введи минимум монет (0 = использовать общий мин. вывод):",
        parse_mode="HTML", reply_markup=_wd_back_kb()
    )
    await call.answer()


@router.message(IsAdmin(), _WdMinState.waiting_wd_prgram_min)
async def adm_set_wd_prgram_min_input(message: Message, state: FSMContext):
    raw = message.text.strip()
    if not raw.isdigit():
        await message.answer("❌ Введи целое число (0 или больше).")
        return
    v = int(raw); s = load_settings(); s["wd_prgram_min"] = v; save_settings(s)
    await state.clear()
    await message.answer(f"✅ Мин. вывод PR Gram: <b>{v} монет</b>", parse_mode="HTML", reply_markup=_wd_back_kb())


# ── Курс USDT на вывод ────────────────────────────────────────────────────────

@router.callback_query(IsAdmin(), F.data == "adm_set_wd_usdt_rate")
async def adm_set_wd_usdt_rate_prompt(call: CallbackQuery, state: FSMContext):
    await state.set_state(_WdMinState.waiting_wd_usdt_rate)
    s = load_settings(); cur = s.get("wd_usdt_rate", 0) or "не задан"
    await call.message.answer(
        f"💎 <b>Курс USDT на вывод</b>\n\n"
        f"Текущий: <b>{cur} монет → 1 USDT</b>\n\n"
        "Введи сколько монет нужно для получения 1 USDT (целое число):",
        parse_mode="HTML", reply_markup=_wd_back_kb()
    )
    await call.answer()


@router.message(IsAdmin(), _WdMinState.waiting_wd_usdt_rate)
async def adm_set_wd_usdt_rate_input(message: Message, state: FSMContext):
    raw = message.text.strip()
    if not raw.isdigit() or int(raw) < 1:
        await message.answer("❌ Введи целое число больше 0.")
        return
    v = int(raw); s = load_settings(); s["wd_usdt_rate"] = v; save_settings(s)
    await state.clear()
    await message.answer(f"✅ Курс вывода USDT: <b>{v} монет → 1 USDT</b>", parse_mode="HTML", reply_markup=_wd_back_kb())


# ── Мин. USDT на вывод ────────────────────────────────────────────────────────

@router.callback_query(IsAdmin(), F.data == "adm_set_wd_usdt_min")
async def adm_set_wd_usdt_min_prompt(call: CallbackQuery, state: FSMContext):
    await state.set_state(_WdMinState.waiting_wd_usdt_min)
    s = load_settings(); cur = s.get("wd_usdt_min", 0) or "не задан"
    await call.message.answer(
        f"💎 <b>Минимальная сумма вывода через USDT</b>\n\n"
        f"Текущая: <b>{cur} монет</b>\n\n"
        "Введи минимум монет (0 = использовать общий мин. вывод):",
        parse_mode="HTML", reply_markup=_wd_back_kb()
    )
    await call.answer()


@router.message(IsAdmin(), _WdMinState.waiting_wd_usdt_min)
async def adm_set_wd_usdt_min_input(message: Message, state: FSMContext):
    raw = message.text.strip()
    if not raw.isdigit():
        await message.answer("❌ Введи целое число (0 или больше).")
        return
    v = int(raw); s = load_settings(); s["wd_usdt_min"] = v; save_settings(s)
    await state.clear()
    await message.answer(f"✅ Мин. вывод USDT: <b>{v} монет</b>", parse_mode="HTML", reply_markup=_wd_back_kb())
