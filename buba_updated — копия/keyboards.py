from aiogram.types import (
    InlineKeyboardMarkup, InlineKeyboardButton
)

# Единый эмодзи для всех кнопок «Назад»
BACK_EMOJI = "5255703720078879038"


# ─── ГЛАВНОЕ МЕНЮ ─────────────────────────────────────────────────────────────
def main_keyboard(is_admin: bool = False) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(text=" Подключить бота", callback_data="menu_bot_connect", style="success", icon_custom_emoji_id="5244837092042750681")],
        [
            InlineKeyboardButton(text=" Профиль", callback_data="profile", style="primary", icon_custom_emoji_id="5445221832074483553"),
            InlineKeyboardButton(text=" Задания", callback_data="menu_tasks", style="primary", icon_custom_emoji_id="5411369574157286161"),
        ],
        [InlineKeyboardButton(text=" Помощь", callback_data="menu_help", style="primary", icon_custom_emoji_id="5362079447136610876")],
    ]
    if is_admin:
        rows.append([InlineKeyboardButton(text="⚙️ Админ панель", callback_data="adm_menu", style="danger")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


# ─── INLINE ПРОФИЛЯ ───────────────────────────────────────────────────────────
def profile_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text=" Пополнить", callback_data="deposit", style="primary", icon_custom_emoji_id="5445355530111437729"),
            InlineKeyboardButton(text=" Вывести", callback_data="withdraw", style="primary", icon_custom_emoji_id="5443127283898405358"),
        ],
        [InlineKeyboardButton(text=" Бонус", callback_data="bonus", style="success", icon_custom_emoji_id="5386526233481730921")],
        [InlineKeyboardButton(text=" Реф. система", callback_data="ref_system", style="success", icon_custom_emoji_id="5271604874419647061")],
        [InlineKeyboardButton(text=" Назад", callback_data="back_main", style="primary", icon_custom_emoji_id=BACK_EMOJI)],
    ])


# ─── INLINE ПОМОЩИ ────────────────────────────────────────────────────────────
# Убрана кнопка «Команды» — помощь показывает только поддержку
def help_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Поддержка", callback_data="help_support", style="success", icon_custom_emoji_id="5321100459790838211")],
        [InlineKeyboardButton(text=" Команды", callback_data="help_commands",style="success")],
        [InlineKeyboardButton(text=" Назад", callback_data="back_main", style="primary", icon_custom_emoji_id=BACK_EMOJI)],
    ])


# ─── INLINE РЕФ. СИСТЕМЫ ──────────────────────────────────────────────────────
def ref_keyboard(bot_username: str, user_id: int) -> InlineKeyboardMarkup:
    ref_link = f"https://t.me/{bot_username}?start=ref{user_id}"
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=" Поделиться ссылкой", url=f"https://t.me/share/url?url={ref_link}", style="success", icon_custom_emoji_id="5307989264665942707")],
        [InlineKeyboardButton(text=" Назад", callback_data="profile", style="primary", icon_custom_emoji_id=BACK_EMOJI)],
    ])


def deposit_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=" Назад", callback_data="profile", style="primary", icon_custom_emoji_id=BACK_EMOJI)],
    ])

def withdraw_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=" Назад", callback_data="profile", style="primary", icon_custom_emoji_id=BACK_EMOJI)],
    ])

def bonus_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=" Назад", callback_data="profile", style="primary", icon_custom_emoji_id=BACK_EMOJI)],
    ])

def back_main_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=" Назад", callback_data="back_main", style="primary", icon_custom_emoji_id=BACK_EMOJI)],
    ])


# ══════════════════════════════════════════════════════════════════════════════
#  АДМИН КЛАВИАТУРЫ
# ══════════════════════════════════════════════════════════════════════════════

def admin_main_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="👥 Пользователи", callback_data="adm_users_0"),
            InlineKeyboardButton(text="💸 Заявки на вывод", callback_data="adm_withdrawals"),
        ],
        [
            InlineKeyboardButton(text="📢 Рассылка", callback_data="adm_broadcast_menu"),
            InlineKeyboardButton(text="📊 Статистика", callback_data="adm_stats"),
        ],
        [InlineKeyboardButton(text="⚙️ Настройки бота", callback_data="adm_settings")],
        [InlineKeyboardButton(text="✖️ Закрыть", callback_data="adm_close")],
    ])


def admin_users_keyboard(users: list, offset: int, total: int, page_size: int = 10) -> InlineKeyboardMarkup:
    rows = []
    for u in users:
        rows.append([InlineKeyboardButton(
            text=f"{'@'+u['username'] if u['username'] else u['full_name']} | 💰{u['balance']}",
            callback_data=f"adm_user_{u['user_id']}"
        )])
    nav = []
    if offset > 0:
        nav.append(InlineKeyboardButton(text="◀️ Назад", callback_data=f"adm_users_{offset - page_size}"))
    if offset + page_size < total:
        nav.append(InlineKeyboardButton(text="Вперёд ▶️", callback_data=f"adm_users_{offset + page_size}"))
    if nav:
        rows.append(nav)
    rows.append([InlineKeyboardButton(text="🔍 Найти юзера", callback_data="adm_search_user")])
    rows.append([InlineKeyboardButton(text="⬅️ Меню", callback_data="adm_menu", icon_custom_emoji_id=BACK_EMOJI)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def admin_user_profile_keyboard(user_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="➕ Выдать монеты", callback_data=f"adm_give_{user_id}"),
            InlineKeyboardButton(text="➖ Снять монеты", callback_data=f"adm_take_{user_id}"),
        ],
        [
            InlineKeyboardButton(text="🎮 История игр", callback_data=f"adm_hist_games_{user_id}"),
            InlineKeyboardButton(text="💳 История пополнений", callback_data=f"adm_hist_deposits_{user_id}"),
        ],
        [
            InlineKeyboardButton(text="💸 История выводов", callback_data=f"adm_hist_withdrawals_{user_id}"),
            InlineKeyboardButton(text="📊 Все операции", callback_data=f"adm_hist_all_{user_id}"),
        ],
        [InlineKeyboardButton(text="🔗 Рефералы", callback_data=f"adm_user_refs_{user_id}")],
        [InlineKeyboardButton(text="⬅️ К списку", callback_data="adm_users_0", icon_custom_emoji_id=BACK_EMOJI)],
    ])


def admin_withdrawals_keyboard(withdrawals: list) -> InlineKeyboardMarkup:
    rows = []
    for w in withdrawals:
        name = f"@{w['username']}" if w.get("username") else w.get("full_name", str(w["user_id"]))
        rows.append([InlineKeyboardButton(
            text=f"#{w['id']} {name} — {w['amount']} монет",
            callback_data=f"adm_wd_{w['id']}"
        )])
    rows.append([InlineKeyboardButton(text="📋 Все заявки", callback_data="adm_wd_all")])
    rows.append([InlineKeyboardButton(text="⬅️ Меню", callback_data="adm_menu", icon_custom_emoji_id=BACK_EMOJI)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def admin_wd_action_keyboard(wd_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Одобрить", callback_data=f"adm_wd_approve_{wd_id}"),
            InlineKeyboardButton(text="❌ Отклонить", callback_data=f"adm_wd_reject_{wd_id}"),
        ],
        [InlineKeyboardButton(text="⬅️ Заявки", callback_data="adm_withdrawals", icon_custom_emoji_id=BACK_EMOJI)],
    ])


def admin_broadcast_menu_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📝 Простая рассылка", callback_data="adm_bc_simple")],
        [InlineKeyboardButton(text="📣 Рассылка с рекламой", callback_data="adm_bc_ads")],
        [InlineKeyboardButton(text="⬅️ Меню", callback_data="adm_menu", icon_custom_emoji_id=BACK_EMOJI)],
    ])


def admin_bc_button_style_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="Красная", callback_data="adm_bc_style_danger", style="danger"),
            InlineKeyboardButton(text="Зелёная", callback_data="adm_bc_style_success", style="success"),
            InlineKeyboardButton(text="Синяя", callback_data="adm_bc_style_primary", style="primary"),
        ],
        [InlineKeyboardButton(text="⬅️ Отмена", callback_data="adm_broadcast_menu", icon_custom_emoji_id=BACK_EMOJI)],
    ])


# ─── НАСТРОЙКИ БОТА — разделы ──────────────────────────────────────────────
def admin_settings_keyboard() -> InlineKeyboardMarkup:
    """Главное меню настроек — разделы."""
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🛠 Основное", callback_data="adm_set_section_main")],
        [InlineKeyboardButton(text="💬 Чаты уведомлений", callback_data="adm_set_section_chats")],
        [InlineKeyboardButton(text="💳 Пополнение", callback_data="adm_set_section_deposit")],
        [InlineKeyboardButton(text="💸 Вывод", callback_data="adm_set_section_withdraw")],
        [InlineKeyboardButton(text="🔗 Рефералы", callback_data="adm_set_section_ref")],
        [InlineKeyboardButton(text="⬅️ Меню", callback_data="adm_menu", icon_custom_emoji_id=BACK_EMOJI)],
    ])


def admin_settings_main_keyboard() -> InlineKeyboardMarkup:
    """Раздел: Основное."""
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="👮 Управление админами", callback_data="adm_set_admins")],
        [InlineKeyboardButton(text="🖼 Баннер меню", callback_data="adm_set_banner")],
        [InlineKeyboardButton(text="🎁 Ежедневный бонус", callback_data="adm_set_bonus_amount")],
        [InlineKeyboardButton(text="📋 Оплата за задание", callback_data="adm_set_task_reward")],
        [InlineKeyboardButton(text="⬅️ Назад к разделам", callback_data="adm_settings", icon_custom_emoji_id=BACK_EMOJI)],
    ])


def admin_settings_chats_keyboard() -> InlineKeyboardMarkup:
    """Раздел: Чаты."""
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🎮 Чат логов игр", callback_data="adm_set_logchat")],
        [InlineKeyboardButton(text="💳 Чат пополнений", callback_data="adm_set_depositchat")],
        [InlineKeyboardButton(text="💸 Чат выводов", callback_data="adm_set_withdrawchat")],
        [InlineKeyboardButton(text="⬅️ Назад к разделам", callback_data="adm_settings", icon_custom_emoji_id=BACK_EMOJI)],
    ])


def admin_settings_deposit_keyboard() -> InlineKeyboardMarkup:
    """Раздел: Пополнение."""
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="⭐ Курс Stars", callback_data="adm_set_stars_rate"),
            InlineKeyboardButton(text="💎 Курс USDT", callback_data="adm_set_crypto_rate"),
        ],
        [InlineKeyboardButton(text="⬅️ Назад к разделам", callback_data="adm_settings", icon_custom_emoji_id=BACK_EMOJI)],
    ])


def admin_settings_withdraw_keyboard() -> InlineKeyboardMarkup:
    """Раздел: Вывод."""
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📌 Мин. сумма вывода", callback_data="adm_set_min_withdraw")],
        [
            InlineKeyboardButton(text="⭐ Курс Stars", callback_data="adm_set_wd_stars_rate"),
            InlineKeyboardButton(text="💚 Курс PR Gram", callback_data="adm_set_wd_prgram_rate"),
        ],
        [InlineKeyboardButton(text="💎 Курс USDT", callback_data="adm_set_wd_usdt_rate")],
        [
            InlineKeyboardButton(text="⭐ Мин. Stars", callback_data="adm_set_wd_stars_min"),
            InlineKeyboardButton(text="💚 Мин. PR Gram", callback_data="adm_set_wd_prgram_min"),
            InlineKeyboardButton(text="💎 Мин. USDT", callback_data="adm_set_wd_usdt_min"),
        ],
        [InlineKeyboardButton(text="⬅️ Назад к разделам", callback_data="adm_settings", icon_custom_emoji_id=BACK_EMOJI)],
    ])


def admin_settings_ref_keyboard() -> InlineKeyboardMarkup:
    """Раздел: Рефералы."""
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="👤 Бонус обычный", callback_data="adm_set_ref_regular"),
            InlineKeyboardButton(text="💎 Бонус премиум", callback_data="adm_set_ref_premium"),
        ],
        [InlineKeyboardButton(text="📋 Условия рефки (заданий)", callback_data="adm_set_ref_tasks")],
        [InlineKeyboardButton(text="⬅️ Назад к разделам", callback_data="adm_settings", icon_custom_emoji_id=BACK_EMOJI)],
    ])


def admin_bc_confirm_keyboard(style: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Отправить всем", callback_data="adm_bc_send_confirm"),
            InlineKeyboardButton(text="⬅️ Отмена", callback_data="adm_broadcast_menu", icon_custom_emoji_id=BACK_EMOJI),
        ],
    ])
