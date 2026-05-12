"""

handlers/games.py

Игры: /мины, /башня, /б (баланс)

Работают ТОЛЬКО в групповых чатах.

"""

import asyncio
import random
from aiogram import Router, F, Bot
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.filters import Command

from database import get_user, update_user, add_transaction
from handlers.admin.sections_text import render_text, safe_answer, safe_edit, safe_send_message

router = Router()

game_sessions: dict[tuple, dict] = {}
crash_games: dict[int, dict] = {}


async def _log_game(bot: Bot, game_name: str, bet: int, user_id: int, username: str | None, outcome: str):
    """Отправляет лог игры в чат логов если он задан."""
    try:
        from handlers.admin.settings import load_settings
        settings = load_settings()
        log_chat = settings.get("log_chat_id")
        if not log_chat:
            return
        name_str = f"@{username}" if username else f"ID: {user_id}"
        text = (
            f"🎮 <b>Игра: {game_name}</b>\n"
            f"├ Ставка: <b>{bet}</b> монет\n"
            f"├ Игрок: {name_str} (<code>{user_id}</code>)\n"
            f"╰ Исход: <b>{outcome}</b>"
        )
        await bot.send_message(log_chat, text, parse_mode="HTML")
    except Exception:
        pass


def is_group(message: Message) -> bool:
    return message.chat.type in ("group", "supergroup")


def is_group_cb(call: CallbackQuery) -> bool:
    return call.message.chat.type in ("group", "supergroup")


# ─── Коэффициенты ─────────────────────────────────────────────────────────────

def mines_multiplier(opened: int, mines: int, total: int = 25) -> float:
    safe = total - mines
    if opened == 0:
        return 1.0
    mult = 1.0
    for i in range(opened):
        mult *= (safe - i) / (total - i)
    return round(0.96 / mult, 2)


def mines_next_multiplier(opened: int, mines: int, total: int = 25) -> float:
    return mines_multiplier(opened + 1, mines, total)


def tower_multiplier(level: int, mines_per_row: int, cols: int = 5) -> float:
    if level == 0:
        return 1.0
    safe_prob = (cols - mines_per_row) / cols
    return round(0.96 / (safe_prob ** level), 2)


# ── Вспомогательная: удалить сообщение без ошибок ─────────────────────────────

async def safe_delete(message) -> None:
    try:
        await message.delete()
    except Exception:
        pass


# ══════════════════════════════════════════════════════════════════════════════
#  /б — БАЛАНС
# ══════════════════════════════════════════════════════════════════════════════

@router.message(Command("б"))
async def cmd_balance(message: Message):
    user = await get_user(message.from_user.id)
    if not user:
        await message.reply("⚠️ Сначала напиши /start")
        return
    await message.reply(
        f"💰 <b>Твой баланс:</b> <b>{user['balance']}</b> монет",
        parse_mode="HTML"
    )


# ══════════════════════════════════════════════════════════════════════════════
#  ИГРА 1: МИНЫ
# ══════════════════════════════════════════════════════════════════════════════

def build_mines_keyboard(session: dict, game_over: bool = False) -> InlineKeyboardMarkup:
    field = session["field"]
    revealed = session["revealed"]
    opened = session["opened"]
    bet = session["bet"]
    mines = session["mines_count"]
    owner = session["owner_id"]

    current_mult = mines_multiplier(opened, mines)
    potential = round(bet * current_mult)

    rows = []
    for row in range(5):
        buttons = []
        for col in range(5):
            idx = row * 5 + col
            if revealed[idx]:
                if field[idx]:
                    btn = InlineKeyboardButton(text="⠀", callback_data=f"mines_noop_{idx}", icon_custom_emoji_id="5276032951342088188")
                else:
                    btn = InlineKeyboardButton(text="⠀", callback_data=f"mines_noop_{idx}", icon_custom_emoji_id="5427168083074628963")
            elif game_over and field[idx]:
                btn = InlineKeyboardButton(text="⠀", callback_data=f"mines_noop_{idx}", icon_custom_emoji_id="5276032951342088188")
            else:
                btn = InlineKeyboardButton(text="⠀", callback_data=f"mines_open_{owner}_{idx}")
            buttons.append(btn)
        rows.append(buttons)

    if not game_over:
        rows.append([
            InlineKeyboardButton(
                text=f"💵 Забрать {potential} монет",
                callback_data=f"mines_cashout_{owner}"
            )
        ])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def build_mines_text(session: dict) -> str:
    opened = session["opened"]
    bet = session["bet"]
    mines = session["mines_count"]
    current_mult = mines_multiplier(opened, mines)
    next_mult = mines_next_multiplier(opened, mines)
    potential = round(bet * current_mult)
    return render_text(
        "games_mines_play",
        user_link=session.get("user_link", ""),
        bet=bet,
        mines=mines,
        current_mult=current_mult,
        next_mult=next_mult,
        potential=potential,
    )


@router.message(Command("мины"))
async def cmd_mines(message: Message):
    if not is_group(message):
        await message.reply("❌ Эта игра доступна только в чате")
        return

    args = message.text.split()
    if len(args) < 3:
        sent = await safe_answer(message, render_text("games_mines_help"))
        # Удаляем команду пользователя
        await safe_delete(message)
        return

    try:
        bet = int(args[1])
        mines_count = int(args[2])
    except ValueError:
        await message.reply("⚠️ Ставка и количество мин должны быть числами.")
        return

    if bet < 1:
        await message.reply("⚠️ Минимальная ставка — <b>1</b> монета.", parse_mode="HTML")
        return
    if mines_count < 3 or mines_count > 24:
        await message.reply("⚠️ Количество мин: от <b>3</b> до <b>24</b>.", parse_mode="HTML")
        return

    user = await get_user(message.from_user.id)
    if not user:
        await message.reply("⚠️ Сначала напиши /start")
        return
    if user["balance"] < bet:
        await message.reply(
            f"❌ Недостаточно монет!\n"
            f"├ Нужно: <b>{bet}</b>\n"
            f"╰ У тебя: <b>{user['balance']}</b>",
            parse_mode="HTML"
        )
        return

    await update_user(
        message.from_user.id,
        balance=user["balance"] - bet,
        games_played=user["games_played"] + 1,
        turnover=user["turnover"] + bet,
        max_bet=max(user["max_bet"], bet),
        min_bet=min(user["min_bet"], bet) if user["min_bet"] > 0 else bet,
    )

    field = [False] * 25
    for pos in random.sample(range(25), mines_count):
        field[pos] = True

    user_name = message.from_user.full_name or message.from_user.username or "Игрок"
    user_id = message.from_user.id
    user_link = f'<a href="tg://user?id={user_id}">{user_name}</a>'

    session = {
        "owner_id": message.from_user.id,
        "user_link": user_link,
        "bet": bet,
        "mines_count": mines_count,
        "field": field,
        "revealed": [False] * 25,
        "opened": 0,
        "active": True,
    }

    # Удаляем команду пользователя перед отправкой игры
    await safe_delete(message)

    sent = await message.answer(
        build_mines_text(session),
        parse_mode="HTML",
        reply_markup=build_mines_keyboard(session)
    )
    game_sessions[(message.chat.id, sent.message_id)] = session


@router.callback_query(F.data.startswith("mines_open_"))
async def mines_open_cell(call: CallbackQuery):
    if not is_group_cb(call):
        await call.answer("❌ Только в группах", show_alert=True)
        return

    parts = call.data.split("_")
    owner_id = int(parts[2])
    idx = int(parts[3])

    if call.from_user.id != owner_id:
        await call.answer("🚫 Это не твоя игра!", show_alert=True)
        return

    key = (call.message.chat.id, call.message.message_id)
    session = game_sessions.get(key)
    if not session or not session["active"]:
        await call.answer("⏹ Игра уже завершена.", show_alert=True)
        return

    if session["revealed"][idx]:
        await call.answer()
        return

    session["revealed"][idx] = True

    if session["field"][idx]:
        session["active"] = False
        await add_transaction(
            owner_id, "game_loss", -session["bet"],
            comment=f"Мины: проигрыш, мин={session['mines_count']}"
        )
        user = await get_user(owner_id)
        await _log_game(
            call.bot, "Мины",
            session["bet"], owner_id,
            user.get("username") if user else None,
            f"❌ Проигрыш (мин={session['mines_count']})"
        )
        await safe_edit(call.message,
            render_text("games_mines_lose", bet=session["bet"], user_link=session.get("user_link", "")),
            reply_markup=build_mines_keyboard(session, game_over=True)
        )
        game_sessions.pop(key, None)
        await call.answer("💥 Мина!", show_alert=True)
    else:
        session["opened"] += 1
        safe_cells = 25 - session["mines_count"]
        if session["opened"] >= safe_cells:
            session["active"] = False
            winnings = round(session["bet"] * mines_multiplier(session["opened"], session["mines_count"]))
            user = await get_user(owner_id)
            await update_user(owner_id, balance=user["balance"] + winnings)
            await add_transaction(
                owner_id, "game_win", winnings,
                comment=f"Мины: все клетки открыты, мин={session['mines_count']}, x{mines_multiplier(session['opened'], session['mines_count'])}"
            )
            await _log_game(
                call.bot, "Мины",
                session["bet"], owner_id,
                user.get("username") if user else None,
                f"✅ Победа — все клетки, x{mines_multiplier(session['opened'], session['mines_count'])}, +{winnings} монет"
            )
            await safe_edit(call.message,
            render_text("games_mines_win", winnings=winnings, user_link=session.get("user_link", "")),
                reply_markup=build_mines_keyboard(session, game_over=True)
            )
            game_sessions.pop(key, None)
        else:
            await safe_edit(call.message,
            build_mines_text(session),
                reply_markup=build_mines_keyboard(session)
            )
        await call.answer("💎 Пусто!")


@router.callback_query(F.data.startswith("mines_cashout_"))
async def mines_cashout(call: CallbackQuery):
    owner_id = int(call.data.split("_")[2])

    if call.from_user.id != owner_id:
        await call.answer("🚫 Это не твоя игра!", show_alert=True)
        return

    key = (call.message.chat.id, call.message.message_id)
    session = game_sessions.get(key)
    if not session or not session["active"]:
        await call.answer("⏹ Игра уже завершена.", show_alert=True)
        return

    if session["opened"] == 0:
        await call.answer("⚠️ Открой хотя бы одну клетку!", show_alert=True)
        return

    session["active"] = False
    mult = mines_multiplier(session["opened"], session["mines_count"])
    winnings = round(session["bet"] * mult)
    user = await get_user(owner_id)
    await update_user(owner_id, balance=user["balance"] + winnings)
    await add_transaction(
        owner_id, "game_win", winnings,
        comment=f"Мины: забрал выигрыш, открыто={session['opened']}, мин={session['mines_count']}, x{mult}"
    )
    await _log_game(
        call.bot, "Мины",
        session["bet"], owner_id,
        user.get("username") if user else None,
        f"💰 Забрал выигрыш, открыто={session['opened']}, x{mult}, +{winnings} монет"
    )

    await safe_edit(call.message,
            render_text("games_mines_cashout", opened=session["opened"], mult=mult, winnings=winnings, user_link=session.get("user_link", "")),
        reply_markup=build_mines_keyboard(session, game_over=True)
    )
    game_sessions.pop(key, None)
    await call.answer(f"💰 +{winnings} монет!", show_alert=True)


@router.callback_query(F.data.startswith("mines_noop_"))
async def mines_noop(call: CallbackQuery):
    await call.answer()


# ══════════════════════════════════════════════════════════════════════════════
#  ИГРА 2: БАШНЯ
# ══════════════════════════════════════════════════════════════════════════════

TOWER_ROWS = 10
TOWER_COLS = 5


def generate_tower(mines_per_row: int) -> list[list[bool]]:
    tower = []
    for _ in range(TOWER_ROWS):
        row = [False] * TOWER_COLS
        for c in random.sample(range(TOWER_COLS), mines_per_row):
            row[c] = True
        tower.append(row)
    return tower


def build_tower_keyboard(session: dict, game_over: bool = False) -> InlineKeyboardMarkup:
    tower = session["tower"]
    current_row = session["current_row"]
    cleared = session["cleared"]
    owner = session["owner_id"]
    bet = session["bet"]
    mines_pr = session["mines_per_row"]

    cleared_map = {r: c for r, c in cleared}
    rows_kb = []

    for vis_row in range(TOWER_ROWS - 1, -1, -1):
        buttons = []
        row_cleared_col = cleared_map.get(vis_row, None)
        is_current = (vis_row == current_row) and not game_over

        for col in range(TOWER_COLS):
            if row_cleared_col is not None:
                if col == row_cleared_col:
                    btn = InlineKeyboardButton(text="⠀", callback_data="tower_noop", icon_custom_emoji_id="5427168083074628963")
                elif tower[vis_row][col]:
                    btn = InlineKeyboardButton(text="⠀", callback_data="tower_noop", icon_custom_emoji_id="5276032951342088188")
                else:
                    btn = InlineKeyboardButton(text="⠀", callback_data="tower_noop")
            elif is_current:
                btn = InlineKeyboardButton(text="⠀", callback_data=f"tower_pick_{owner}_{vis_row}_{col}")
            else:
                btn = InlineKeyboardButton(text="⠀", callback_data="tower_noop")
            buttons.append(btn)
        rows_kb.append(buttons)

    if not game_over and len(cleared) > 0:
        level = len(cleared)
        winnings = round(bet * tower_multiplier(level, mines_pr))
        rows_kb.append([
            InlineKeyboardButton(
                text=f"💵 Забрать {winnings} монет",
                callback_data=f"tower_cashout_{owner}"
            )
        ])

    return InlineKeyboardMarkup(inline_keyboard=rows_kb)


def build_tower_text(session: dict) -> str:
    bet = session["bet"]
    mines_pr = session["mines_per_row"]
    level = len(session["cleared"])
    current_mult = tower_multiplier(level, mines_pr)
    next_mult = tower_multiplier(level + 1, mines_pr)
    potential = round(bet * current_mult)
    return render_text(
        "games_tower_play",
        user_link=session.get("user_link", ""),
        bet=bet,
        mines_pr=mines_pr,
        level=level,
        total=TOWER_ROWS,
        current_mult=current_mult,
        next_mult=next_mult,
        potential=potential,
    )


@router.message(Command("башня"))
async def cmd_tower(message: Message):
    if not is_group(message):
        await message.reply("❌ Эта игра доступна только в чате")
        return

    args = message.text.split()
    if len(args) < 3:
        await safe_delete(message)
        await safe_answer(message, render_text("games_tower_help"))
        return

    try:
        bet = int(args[1])
        mines_per_row = int(args[2])
    except ValueError:
        await message.reply("⚠️ Ставка и количество мин должны быть числами.")
        return

    if bet < 1:
        await message.reply("⚠️ Минимальная ставка — <b>1</b> монета.", parse_mode="HTML")
        return
    if mines_per_row < 1 or mines_per_row > 4:
        await message.reply("⚠️ Количество мин в ряду: от <b>1</b> до <b>4</b>.", parse_mode="HTML")
        return

    user = await get_user(message.from_user.id)
    if not user:
        await message.reply("⚠️ Сначала напиши /start")
        return
    if user["balance"] < bet:
        await message.reply(
            f"❌ Недостаточно монет!\n"
            f"├ Нужно: <b>{bet}</b>\n"
            f"╰ У тебя: <b>{user['balance']}</b>",
            parse_mode="HTML"
        )
        return

    await update_user(
        message.from_user.id,
        balance=user["balance"] - bet,
        games_played=user["games_played"] + 1,
        turnover=user["turnover"] + bet,
        max_bet=max(user["max_bet"], bet),
        min_bet=min(user["min_bet"], bet) if user["min_bet"] > 0 else bet,
    )

    user_name = message.from_user.full_name or message.from_user.username or "Игрок"
    user_id_t = message.from_user.id
    user_link_t = f'<a href="tg://user?id={user_id_t}">{user_name}</a>'

    session = {
        "owner_id": message.from_user.id,
        "user_link": user_link_t,
        "bet": bet,
        "mines_per_row": mines_per_row,
        "tower": generate_tower(mines_per_row),
        "cleared": [],
        "current_row": 0,
        "active": True,
    }

    # Удаляем команду пользователя перед стартом игры
    await safe_delete(message)

    sent = await message.answer(
        build_tower_text(session),
        parse_mode="HTML",
        reply_markup=build_tower_keyboard(session)
    )
    game_sessions[(message.chat.id, sent.message_id)] = session


@router.callback_query(F.data.startswith("tower_pick_"))
async def tower_pick(call: CallbackQuery):
    if not is_group_cb(call):
        await call.answer("❌ Только в группах", show_alert=True)
        return

    parts = call.data.split("_")
    owner_id = int(parts[2])
    row = int(parts[3])
    col = int(parts[4])

    if call.from_user.id != owner_id:
        await call.answer("🚫 Это не твоя игра!", show_alert=True)
        return

    key = (call.message.chat.id, call.message.message_id)
    session = game_sessions.get(key)
    if not session or not session["active"]:
        await call.answer("⏹ Игра уже завершена.", show_alert=True)
        return
    if row != session["current_row"]:
        await call.answer("⚠️ Выбери ячейку на активном ряду!", show_alert=True)
        return

    if session["tower"][row][col]:
        session["active"] = False
        session["cleared"].append((row, col))
        await add_transaction(
            owner_id, "game_loss", -session["bet"],
            comment=f"Башня: проигрыш на уровне {row + 1}, мин в ряду={session['mines_per_row']}"
        )
        user = await get_user(owner_id)
        await _log_game(
            call.bot, "Башня",
            session["bet"], owner_id,
            user.get("username") if user else None,
            f"❌ Проигрыш на уровне {row + 1} (мин в ряду={session['mines_per_row']})"
        )
        await safe_edit(call.message,
            render_text("games_tower_lose", level=row + 1, bet=session["bet"], user_link=session.get("user_link", "")),
            reply_markup=build_tower_keyboard(session, game_over=True)
        )
        game_sessions.pop(key, None)
        await call.answer("💥 Мина!", show_alert=True)
    else:
        session["cleared"].append((row, col))
        session["current_row"] += 1

        if session["current_row"] >= TOWER_ROWS:
            session["active"] = False
            mult = tower_multiplier(TOWER_ROWS, session["mines_per_row"])
            winnings = round(session["bet"] * mult)
            user = await get_user(owner_id)
            await update_user(owner_id, balance=user["balance"] + winnings)
            await add_transaction(
                owner_id, "game_win", winnings,
                comment=f"Башня: все уровни пройдены, мин в ряду={session['mines_per_row']}, x{mult}"
            )
            await _log_game(
                call.bot, "Башня",
                session["bet"], owner_id,
                user.get("username") if user else None,
                f"✅ Все уровни пройдены, x{mult}, +{winnings} монет"
            )
            await safe_edit(call.message,
            render_text("games_tower_win", winnings=winnings, user_link=session.get("user_link", "")),
                reply_markup=build_tower_keyboard(session, game_over=True)
            )
            game_sessions.pop(key, None)
            await call.answer(f"🏆 +{winnings} монет!")
        else:
            await safe_edit(call.message,
            build_tower_text(session),
                reply_markup=build_tower_keyboard(session)
            )
            await call.answer("💎 Пройдено!")


@router.callback_query(F.data.startswith("tower_cashout_"))
async def tower_cashout(call: CallbackQuery):
    owner_id = int(call.data.split("_")[2])

    if call.from_user.id != owner_id:
        await call.answer("🚫 Это не твоя игра!", show_alert=True)
        return

    key = (call.message.chat.id, call.message.message_id)
    session = game_sessions.get(key)
    if not session or not session["active"]:
        await call.answer("⏹ Игра уже завершена.", show_alert=True)
        return

    level = len(session["cleared"])
    if level == 0:
        await call.answer("⚠️ Пройди хотя бы один уровень!", show_alert=True)
        return

    session["active"] = False
    mult = tower_multiplier(level, session["mines_per_row"])
    winnings = round(session["bet"] * mult)
    user = await get_user(owner_id)
    await update_user(owner_id, balance=user["balance"] + winnings)
    await add_transaction(
        owner_id, "game_win", winnings,
        comment=f"Башня: забрал выигрыш, уровень={level}/{TOWER_ROWS}, мин в ряду={session['mines_per_row']}, x{mult}"
    )
    await _log_game(
        call.bot, "Башня",
        session["bet"], owner_id,
        user.get("username") if user else None,
        f"💰 Забрал выигрыш, уровень={level}/{TOWER_ROWS}, x{mult}, +{winnings} монет"
    )

    await safe_edit(call.message,
            render_text("games_tower_cashout", level=level, total=TOWER_ROWS, mult=mult, winnings=winnings, user_link=session.get("user_link", "")),
        reply_markup=build_tower_keyboard(session, game_over=True)
    )
    game_sessions.pop(key, None)
    await call.answer(f"💰 +{winnings} монет!", show_alert=True)


@router.callback_query(F.data == "tower_noop")
async def tower_noop(call: CallbackQuery):
    await call.answer()


# ══════════════════════════════════════════════════════════════════════════════
#  ИГРА 3: КОСТИ
# ══════════════════════════════════════════════════════════════════════════════

@router.message(Command("кости"))
async def cmd_dice(message: Message, bot: Bot):
    if not is_group(message):
        await message.reply("❌ Эта игра доступна только в чате")
        return

    args = message.text.split()
    if len(args) < 3:
        await safe_delete(message)
        await safe_answer(message, render_text("games_dice_help"))
        return

    try:
        bet = int(args[1])
        target = args[2].lower()
    except ValueError:
        await message.reply("⚠️ Ставка должна быть числом.")
        return

    if bet < 1:
        await message.reply("⚠️ Минимальная ставка — 1 монета.")
        return

    user = await get_user(message.from_user.id)
    if not user or user["balance"] < bet:
        await message.reply(f"❌ Недостаточно монет! Баланс: <b>{user['balance'] if user else 0}</b>", parse_mode="HTML")
        return

    await update_user(
        message.from_user.id,
        balance=user["balance"] - bet,
        games_played=user["games_played"] + 1,
        turnover=user["turnover"] + bet
    )

    # Удаляем команду пользователя перед броском
    await safe_delete(message)

    msg_dice = await message.answer_dice(emoji="🎲")
    value = msg_dice.dice.value

    await asyncio.sleep(4)

    is_win = False
    multiplier = 1.9

    if target == "б" and value >= 4:
        is_win = True
    elif target == "м" and value <= 3:
        is_win = True
    elif target == "чет" and value % 2 == 0:
        is_win = True
    elif target == "нечет" and value % 2 != 0:
        is_win = True
    elif target.isdigit() and int(target) == value:
        is_win = True
        multiplier = 5.0

    user_name = message.from_user.full_name or message.from_user.username or "Игрок"
    user_link = f'<a href="tg://user?id={message.from_user.id}">{user_name}</a>'

    if is_win:
        winnings = round(bet * multiplier)
        current_user = await get_user(message.from_user.id)
        await update_user(message.from_user.id, balance=current_user["balance"] + winnings)
        result_text = render_text("games_dice_win", value=value, winnings=winnings, user_link=user_link)
        outcome_log = f"✅ Победа (выпало {value}, тип: {target})"
        await add_transaction(message.from_user.id, "game_win", winnings, comment=f"Кости: победа на {target}")
    else:
        result_text = render_text("games_dice_lose", value=value, bet=bet, user_link=user_link)
        outcome_log = f"❌ Проигрыш (выпало {value}, тип: {target})"
        await add_transaction(message.from_user.id, "game_loss", -bet, comment=f"Кости: проигрыш на {target}")

    # Удаляем анимацию кубика и отправляем результат
    await safe_delete(msg_dice)
    await safe_answer(message, result_text)

    await _log_game(
        bot, "Кости", bet,
        message.from_user.id,
        message.from_user.username,
        outcome_log
    )


# ══════════════════════════════════════════════════════════════════════════════
#  ИГРА 4: СЛОТЫ
# ══════════════════════════════════════════════════════════════════════════════

@router.message(Command("слоты"))
async def cmd_slots(message: Message, bot: Bot):
    if not is_group(message):
        await message.reply("❌ Эта игра доступна только в чате")
        return

    args = message.text.split()
    if len(args) < 2:
        await safe_delete(message)
        await safe_answer(message, render_text("games_slots_help"))
        return

    try:
        bet = int(args[1])
    except ValueError:
        await message.reply("⚠️ Ставка должна быть числом.")
        return

    if bet < 1:
        await message.reply("⚠️ Минимальная ставка — 1 монета.")
        return

    user = await get_user(message.from_user.id)
    if not user:
        await message.reply("⚠️ Сначала напиши /start")
        return
    if user["balance"] < bet:
        await message.reply(
            f"❌ Недостаточно монет!\n"
            f"├ Нужно: <b>{bet}</b>\n"
            f"╰ У тебя: <b>{user['balance']}</b>",
            parse_mode="HTML"
        )
        return

    await update_user(
        message.from_user.id,
        balance=user["balance"] - bet,
        games_played=user["games_played"] + 1,
        turnover=user["turnover"] + bet,
        max_bet=max(user["max_bet"], bet),
        min_bet=min(user["min_bet"], bet) if user["min_bet"] > 0 else bet,
    )

    user_name = message.from_user.full_name or message.from_user.username or "Игрок"
    user_link = f'<a href="tg://user?id={message.from_user.id}">{user_name}</a>'
    chat_id = message.chat.id

    await safe_delete(message)

    # Отправляем анимацию слотов как в костях
    msg_slots = await bot.send_dice(chat_id, emoji="🎰")
    dice_value = msg_slots.dice.value  # 1–64; 64 = 777 (джекпот)

    await asyncio.sleep(3)

    # Определяем результат по значению dice
    # value=64 → 777 (джекпот)
    # value=1,22,43 → BAR (тройная, но не 777)
    # остальные тройные комбинации по значениям Telegram
    # Telegram slot values: 1=bar,bar,bar 22=grape,grape,grape 43=lemon,lemon,lemon 64=7,7,7
    # Для простоты: 64=джекпот x5, любое кратное 21+1 = тройная x2
    JACKPOT_VALUE = 64
    TRIPLE_VALUES = {1, 22, 43, 64}  # все тройные комбинации в Telegram слотах

    if dice_value == JACKPOT_VALUE:
        multiplier = 5.0
        winnings = round(bet * multiplier)
        current_user = await get_user(message.from_user.id)
        await update_user(message.from_user.id, balance=current_user["balance"] + winnings)
        await add_transaction(message.from_user.id, "game_win", winnings, comment=f"Слоты: ДЖЕКПОТ 777, x{multiplier}")
        result_text = (
            f"🎰 <b>СЛОТЫ</b>\n"
            f"━━━━━━━━━━━━━━━━━━━━━\n"
            f"👤 {user_link}\n\n"
            f"🏆 <b>ДЖЕКПОТ! 7️⃣7️⃣7️⃣</b>\n"
            f"✅ Победа: Выпал джекпот 777! Максимальный выигрыш!\n"
            f"╰ Выигрыш: <b>+{winnings}</b> монет 🎉"
        )
        outcome_log = f"🎰 ДЖЕКПОТ 777, x{multiplier}, +{winnings} монет"
    elif dice_value in TRIPLE_VALUES:
        multiplier = 2.0
        winnings = round(bet * multiplier)
        current_user = await get_user(message.from_user.id)
        await update_user(message.from_user.id, balance=current_user["balance"] + winnings)
        await add_transaction(message.from_user.id, "game_win", winnings, comment=f"Слоты: тройная комбинация, x{multiplier}")
        result_text = (
            f"🎰 <b>СЛОТЫ</b>\n"
            f"━━━━━━━━━━━━━━━━━━━━━\n"
            f"👤 {user_link}\n\n"
            f"✅ Победа: Три одинаковых! Комбинация сыграла.\n"
            f"╰ Выигрыш: <b>+{winnings}</b> монет 🎉"
        )
        outcome_log = f"✅ Тройная комбинация, x{multiplier}, +{winnings} монет"
    else:
        await add_transaction(message.from_user.id, "game_loss", -bet, comment="Слоты: проигрыш")
        result_text = (
            f"🎰 <b>СЛОТЫ</b>\n"
            f"━━━━━━━━━━━━━━━━━━━━━\n"
            f"👤 {user_link}\n\n"
            f"❌ Поражение: Нет комбинации. Попробуй снова!\n"
            f"╰ Ставка <b>{bet}</b> монет сгорела 🔥"
        )
        outcome_log = f"❌ Проигрыш"

    await bot.send_message(chat_id, result_text, parse_mode="HTML")

    await _log_game(
        bot, "Слоты", bet,
        message.from_user.id,
        message.from_user.username,
        outcome_log
    )


@router.message(Command("дать"), F.chat.type.in_({"group", "supergroup"}))
async def cmd_give(message: Message, bot: Bot):
    # 1. Проверяем наличие реплая
    reply = message.reply_to_message
    
    if not reply:
        await message.reply(
            "⚠️ Ответь на сообщение человека, которому хочешь перевести монеты.\n"
            "Пример: ответить на сообщение и написать <code>/дать 500</code>",
            parse_mode="HTML"
        )
        return

    # 2. Проверяем отправителя реплая
    receiver = reply.from_user
    if not receiver or receiver.is_bot:
        await message.reply("❌ Нельзя перевести монеты боту или системе.")
        return

    if receiver.id == message.from_user.id:
        await message.reply("❌ Нельзя переводить монеты самому себе.")
        return

    # 3. Парсим сумму (более надежный способ)
    args = message.text.split()
    if len(args) < 2:
        await message.reply("⚠️ Укажи сумму. Пример: <code>/дать 500</code>", parse_mode="HTML")
        return

    try:
        amount = int(args[1])
    except ValueError:
        await message.reply("⚠️ Сумма должна быть целым числом.")
        return

    if amount < 1:
        await message.reply("⚠️ Минимальная сумма — 1 монета.")
        return

    # 4. Работа с БД
    sender_id = message.from_user.id
    sender = await get_user(sender_id)
    
    if not sender:
        await message.reply("⚠️ Сначала напиши /start в личке с ботом.")
        return

    if sender["balance"] < amount:
        await message.reply(
            f"❌ Недостаточно монет!\n"
            f"├ Нужно: <b>{amount}</b>\n"
            f"╰ У тебя: <b>{sender['balance']}</b>",
            parse_mode="HTML"
        )
        return

    receiver_user = await get_user(receiver.id)
    if not receiver_user:
        await message.reply("❌ Пользователь не зарегистрирован в боте.")
        return

    # 5. Выполнение транзакции
    try:
        await update_user(sender_id, balance=sender["balance"] - amount)
        await update_user(receiver.id, balance=receiver_user["balance"] + amount)

        await add_transaction(sender_id, "transfer_out", -amount, 
                              comment=f"Перевод → {receiver.full_name}")
        await add_transaction(receiver.id, "transfer_in", amount, 
                              comment=f"Перевод ← {message.from_user.full_name}")
    except Exception as e:
        await message.reply(f"Ошибочка при записи в БД: {e}")
        return

    # 6. Красивый вывод
    sender_link = f'<a href="tg://user?id={sender_id}">{message.from_user.full_name}</a>'
    receiver_link = f'<a href="tg://user?id={receiver.id}">{receiver.full_name}</a>'

    await safe_delete(message)
    await bot.send_message(
        message.chat.id,
        f"💸 <b>Перевод выполнен!</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━━\n"
        f"├ От: {sender_link}\n"
        f"├ Кому: {receiver_link}\n"
        f"╰ Сумма: <b>{amount}</b> монет 💰",
        parse_mode="HTML"
    )

# Если команда пришла в ЛС
@router.message(Command("дать"), F.chat.type == "private")
async def cmd_give_private(message: Message):
    await message.reply("❌ Команда доступна только в группах.")