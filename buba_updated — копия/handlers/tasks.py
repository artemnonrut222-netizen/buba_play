import asyncio
import logging
import aiohttp

from aiogram import Router, F, Bot
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder

from config import BOTOHUB_API, BOTOHUB_URL, TASKS_REWARD
from database import get_user, update_user, add_transaction, check_and_give_ref_bonus
from handlers.admin.sections_text import render_text, safe_send_message

router = Router()
logger = logging.getLogger(__name__)

# Состояние текущего задания для каждого пользователя
user_tasks: dict[int, dict] = {}

# Хранилище message_id последнего сообщения бота для каждого пользователя
user_last_bot_msg: dict[int, int] = {}


def _get_task_reward() -> int:
    """Читает размер оплаты за задание из настроек (с fallback на config)."""
    try:
        from handlers.admin.settings import load_settings
        s = load_settings()
        return s.get("task_reward", TASKS_REWARD) or TASKS_REWARD
    except Exception:
        return TASKS_REWARD


async def _delete_last_bot_msg(bot: Bot, chat_id: int, user_id: int):
    """Удаляет последнее сообщение бота для данного пользователя."""
    msg_id = user_last_bot_msg.pop(user_id, None)
    if msg_id:
        try:
            await bot.delete_message(chat_id, msg_id)
        except Exception:
            pass


async def _safe_send_and_track(bot: Bot, chat_id: int, user_id: int, text: str, reply_markup=None):
    """Отправляет сообщение и запоминает его message_id для последующего удаления."""
    from handlers.admin.sections_text import safe_send_message as _ssm
    # Отправляем через safe_send_message, но нам нужен message_id — используем bot напрямую
    import re
    from handlers.admin.sections_text import _needs_entities, parse_html_to_entities
    try:
        if _needs_entities(text):
            clean, ents = parse_html_to_entities(text)
            sent = await bot.send_message(chat_id, clean, entities=ents or None, reply_markup=reply_markup)
        else:
            sent = await bot.send_message(chat_id, text, parse_mode="HTML", reply_markup=reply_markup)
        user_last_bot_msg[user_id] = sent.message_id
    except Exception:
        try:
            clean = re.sub(r'<[^>]+>', '', text)
            sent = await bot.send_message(chat_id, clean, reply_markup=reply_markup)
            user_last_bot_msg[user_id] = sent.message_id
        except Exception:
            pass


# ─── Botohub API ──────────────────────────────────────────────────────────────

async def _get_botohub_task(chat_id: int, skip: bool = False) -> dict:
    """Запрашивает задание у Botohub."""
    payload = {"chat_id": chat_id, "is_task": True, "skip": skip}
    headers = {"Content-Type": "application/json", "Auth": BOTOHUB_API}
    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(BOTOHUB_URL, json=payload, headers=headers) as resp:
                return await resp.json()
    except Exception as e:
        logger.error(f"Botohub ошибка: {e}")
        return {}


def _task_url(data: dict) -> str | None:
    tasks = data.get("tasks") or []
    return tasks[0] if tasks else None


def _is_done(data: dict) -> bool:
    return data.get("skip") or data.get("completed") or not data.get("tasks")


def _task_btn_text(url: str) -> str:
    path = url.rstrip("/").split("/")[-1].lower()
    if "bot" in path:
        return "Запустить бота"
    return "Подписаться на канал"

def _task_btn_emoji(url: str) -> str:
    path = url.rstrip("/").split("/")[-1].lower()
    if "bot" in path:
        return "5197304993920616826"
    return "5197304993920616826"

def _task_action_text(url: str) -> str:
    path = url.rstrip("/").split("/")[-1].lower()
    if "bot" in path:
        return "Запусти бота"
    return "Подпишись на канал"



def _task_kb(url: str) -> InlineKeyboardMarkup:
    action_emoji = "5197304993920616826"
    check_emoji = "5411197345968701560"
    home_emoji = "5278702045883292456"
    skip_emoji = "5391222552586639388"

    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(
            text=_task_btn_text(url),
            url=url,
            icon_custom_emoji_id=action_emoji
        )],
        [InlineKeyboardButton(
            text="Проверить выполнение",
            callback_data="tasks_check",
            icon_custom_emoji_id=check_emoji
        )],
        [
            InlineKeyboardButton(
                text="Главное меню",
                callback_data="back_main",
                icon_custom_emoji_id=home_emoji
            ),
            InlineKeyboardButton(
                text="Пропустить",
                callback_data="tasks_skip",
                icon_custom_emoji_id=skip_emoji
            ),
        ],
    ])


def _done_kb():
    kb = InlineKeyboardBuilder()
    kb.button(text="🔄 Проверить снова", callback_data="tasks_reload")
    kb.button(text="🏠 Главное меню", callback_data="back_main")
    kb.adjust(1)
    return kb.as_markup()


async def _show_task(bot: Bot, chat_id: int, user_id: int, data: dict):
    """Показывает задание или финальное сообщение о завершении."""
    reward = _get_task_reward()

    if _is_done(data):
        # Все задания в наборе завершены — показываем финальное сообщение
        await check_and_give_ref_bonus(user_id, bot)

        await _delete_last_bot_msg(bot, chat_id, user_id)
        await _safe_send_and_track(
            bot, chat_id, user_id,
            render_text("tasks_done", name="", balance="", reward=reward),
            reply_markup=_done_kb()
        )
        user_tasks.pop(user_id, None)
        return

    url = _task_url(data)
    text = render_text(
        "tasks",
        action=_task_action_text(url),
        reward=reward,
        name="",
        balance=""
    )
    await _delete_last_bot_msg(bot, chat_id, user_id)
    await _safe_send_and_track(bot, chat_id, user_id, text, reply_markup=_task_kb(url))

    # Сохраняем текущий URL для проверки
    user_tasks[user_id] = {"url": url}


# ─── Кнопка «📋 Задания» ──────────────────────────────────────────────────────

@router.callback_query(F.data == "menu_tasks")
async def tasks_menu_cb(call: CallbackQuery, bot: Bot):
    await call.answer()
    user_id = call.from_user.id

    # Удаляем предыдущее сообщение бота
    await _delete_last_bot_msg(bot, call.message.chat.id, user_id)

    msg = await call.message.answer("⏳ Загружаю задание...")
    data = await _get_botohub_task(user_id, skip=False)
    await msg.delete()

    await _show_task(bot, call.message.chat.id, user_id, data)


# ─── Перезагрузить задания ────────────────────────────────────────────────────

@router.callback_query(F.data == "tasks_reload")
async def tasks_reload(call: CallbackQuery, bot: Bot):
    await call.answer()
    user_id = call.from_user.id

    # Удаляем предыдущее сообщение бота
    await _delete_last_bot_msg(bot, call.message.chat.id, user_id)

    msg = await call.message.answer("⏳ Загружаю задание...")
    data = await _get_botohub_task(user_id, skip=False)
    await msg.delete()

    await _show_task(bot, call.message.chat.id, user_id, data)


# ─── Проверить выполнение ─────────────────────────────────────────────────────

@router.callback_query(F.data == "tasks_check")
async def tasks_check(call: CallbackQuery, bot: Bot):
    user_id = call.from_user.id

    data = await _get_botohub_task(user_id, skip=False)
    prev_success = data.get("prev_success", False)
    prev_outdated = data.get("prev_outdated", False)

    if prev_success and not prev_outdated:
        reward = _get_task_reward()

        # Начисляем монеты и увеличиваем счётчик заданий
        user = await get_user(user_id)
        new_balance = user["balance"] + reward
        new_tasks_done = user["tasks_done"] + 1
        await update_user(user_id, balance=new_balance, tasks_done=new_tasks_done)
        await add_transaction(user_id, type_="tasks", amount=reward, comment="Выполнение задания")

        # Проверяем реф бонус после каждого выполненного задания
        await check_and_give_ref_bonus(user_id, bot)

        await call.answer(f"✅ +{reward} монет начислено! 🎉", show_alert=True)

        # Удаляем текущее сообщение с заданием
        try:
            await call.message.delete()
        except Exception:
            pass
        user_last_bot_msg.pop(user_id, None)

        next_data = await _get_botohub_task(user_id, skip=False)
        await _show_task(bot, call.message.chat.id, user_id, next_data)
    else:
        await call.answer(
            "❌ Задание не выполнено.\nПопробуй ещё раз! (если не выходит — пропусти)",
            show_alert=True
        )


# ─── Пропустить задание ───────────────────────────────────────────────────────

@router.callback_query(F.data == "tasks_skip")
async def tasks_skip(call: CallbackQuery, bot: Bot):
    await call.answer("Пропускаю...")
    user_id = call.from_user.id

    data = await _get_botohub_task(user_id, skip=True)

    # Удаляем текущее сообщение с заданием
    try:
        await call.message.delete()
    except Exception:
        pass
    user_last_bot_msg.pop(user_id, None)

    await _show_task(bot, call.message.chat.id, user_id, data)
