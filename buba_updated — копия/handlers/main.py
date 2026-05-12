import logging

from aiogram import Router, F, Bot
from aiogram.types import Message, CallbackQuery
from aiogram.filters import CommandStart
from aiogram.enums import ParseMode  # noqa: F401 (может использоваться в других местах)
from flyerapi import Flyer

from config import ADMIN_IDS, FLYER_API_KEY
from database import get_user, create_user
from keyboards import main_keyboard
from handlers.admin.sections_text import render_text, render_text_with_entities

router = Router()
logger = logging.getLogger(__name__)

flyer = Flyer(FLYER_API_KEY)

# Сообщение ОП — Flyer сам его отправит если пользователь не подписан
FLYER_MESSAGE = {
    "rows": 2,
    "text": "🤍 Подпишитесь на наши ресурсы!\n └ Без этого у вас не будет доступа к боту.\n\nПосле подписки напишите /start",
    "button_channel": "Подписаться",
    "button_bot": "Запустить",
    "button_url": "Перейти",
    "button_boost": "Голосовать",
    "button_fp": "Выполнить",
}


def get_all_admin_ids() -> list[int]:
    try:
        from handlers.admin.settings import load_settings
        settings = load_settings()
        extra = settings.get("extra_admins", [])
        return list(set(ADMIN_IDS + extra))
    except Exception:
        return list(ADMIN_IDS)


def get_banner() -> str | None:
    """Возвращает file_id баннера из настроек."""
    try:
        from handlers.admin.settings import load_settings
        settings = load_settings()
        return settings.get("banner_photo_id") or settings.get("menu_photo_id")
    except Exception:
        return None


async def send_main_menu(target, bot: Bot, is_admin: bool, text: str = None):
    """Отправляет главное меню — с баннером если задан, иначе просто текст.
    Поддерживает премиум-эмодзи через entities."""
    banner_id = get_banner()
    kb = main_keyboard(is_admin)
    msg = target.message if isinstance(target, CallbackQuery) else target
    if text is None:
        text = render_text("start")

    # ВАЖНО: parse_mode и entities конфликтуют в Telegram API.
    # Если передать оба, entities игнорируются — премиум-эмодзи и blockquote пропадают.
    # При наличии спецтегов парсим ВСЕ HTML-теги вручную и убираем parse_mode.
    import re as _re
    from handlers.admin.sections_text import parse_html_to_entities, _needs_entities
    try:
        if _needs_entities(text):
            clean_text, emoji_entities = parse_html_to_entities(text)
            use_parse_mode = None
        else:
            clean_text, emoji_entities = text, []
            use_parse_mode = "HTML"

        if banner_id:
            await msg.answer_photo(
                photo=banner_id,
                caption=clean_text,
                parse_mode=use_parse_mode,
                caption_entities=emoji_entities or None,
                reply_markup=kb
            )
        else:
            await msg.answer(
                text=clean_text,
                parse_mode=use_parse_mode,
                entities=emoji_entities or None,
                reply_markup=kb
            )
    except Exception:
        try:
            # Fallback: убираем все теги и отправляем plain text
            plain = _re.sub(r'<[^>]+>', '', text)
            if banner_id:
                await msg.answer_photo(photo=banner_id, caption=plain, reply_markup=kb)
            else:
                await msg.answer(text=plain, reply_markup=kb)
        except Exception:
            pass


# ─── /start ───────────────────────────────────────────────────────────────────

@router.message(CommandStart())
async def cmd_start(message: Message, bot: Bot):
    user = message.from_user
    user_id = user.id
    username = user.username or ""
    full_name = user.full_name or ""
    is_premium = bool(user.is_premium)
    is_admin = user_id in get_all_admin_ids()
    language_code = user.language_code or "ru"

    args = message.text.split()
    ref_id = None
    if len(args) > 1 and args[1].startswith("ref"):
        try:
            ref_id = int(args[1][3:])
            if ref_id == user_id:
                ref_id = None
        except ValueError:
            ref_id = None

    existing = await get_user(user_id)
    is_new_user = existing is None

    # ─── ОП через Flyer ───────────────────────────────────────────────────────
    # Flyer проверяет подписку на каналы.
    # Если не подписан — сам отправит сообщение с кнопками и вернёт False.
    # Пользователь подпишется и напишет /start снова.
    allowed = True
    try:
        allowed = await flyer.check(
            user_id,
            language_code=language_code,
            message=FLYER_MESSAGE
        )
    except Exception as e:
        logger.warning(f"Flyer ОП ошибка (пропускаем): {e}")
        allowed = True

    if not allowed:
        # Flyer уже сам отправил сообщение с кнопками подписки
        return

    # ─── Прошёл ОП — пускаем в бот ───────────────────────────────────────────
    # Реферал сохраняем в БД, но бонус НЕ выдаём сразу —
    # он будет выдан когда реферал выполнит нужное кол-во заданий (см. tasks.py)
    await create_user(
        user_id, username, full_name,
        ref_id=ref_id if is_new_user else None,
        is_premium=is_premium
    )

    # Уведомляем реферера о новом реферале
    if is_new_user and ref_id:
        try:
            from database import _get_ref_tasks_required
            required = _get_ref_tasks_required()
            ref_display = f"@{username}" if username else full_name or str(user_id)

            # Проверяем, есть ли активные каналы ОП (Flyer)
            has_sponsors = False
            try:
                channels = await flyer.get_channels()
                has_sponsors = bool(channels)
            except Exception:
                has_sponsors = False

            if has_sponsors:
                notif_text = (
                    f"👤 Ваш человек {ref_display} зашёл по вашей ссылке и подписался на спонсоров.\n\n"
                    f"⏳ Ждём выполнение заданий ({required} шт.) — после этого вы получите награду."
                )
            else:
                notif_text = (
                    f"👤 Ваш человек {ref_display} зашёл по вашей ссылке.\n\n"
                    f"⏳ Ждём выполнение заданий ({required} шт.) — после этого вы получите награду."
                )

            await bot.send_message(ref_id, notif_text)
        except Exception:
            pass

    if is_new_user and ref_id:
        await send_main_menu(
            message, bot, is_admin,
            render_text("start_ref")
        )
    else:
        await send_main_menu(
            message, bot, is_admin,
            render_text("start")
        )


# ─── Назад в главное меню ─────────────────────────────────────────────────────

@router.callback_query(F.data == "back_main")
async def back_to_main(call: CallbackQuery, bot: Bot):
    is_admin = call.from_user.id in get_all_admin_ids()
    try:
        await call.message.delete()
    except Exception:
        pass
    await send_main_menu(call, bot, is_admin)
    await call.answer()
