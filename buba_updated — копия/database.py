import aiosqlite
from datetime import datetime

DB_PATH = "buba.db"


async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id      INTEGER PRIMARY KEY,
                username     TEXT,
                full_name    TEXT,
                balance      INTEGER DEFAULT 0,
                deposited    INTEGER DEFAULT 0,
                games_played INTEGER DEFAULT 0,
                max_bet      INTEGER DEFAULT 0,
                min_bet      INTEGER DEFAULT 0,
                turnover     INTEGER DEFAULT 0,
                ref_id       INTEGER DEFAULT NULL,
                ref_count    INTEGER DEFAULT 0,
                ref_earned   INTEGER DEFAULT 0,
                tasks_done   INTEGER DEFAULT 0,
                last_bonus   TEXT DEFAULT NULL,
                created_at   TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        try:
            await db.execute("ALTER TABLE users ADD COLUMN last_bonus TEXT DEFAULT NULL")
        except Exception:
            pass
        try:
            await db.execute("ALTER TABLE users ADD COLUMN ref_bonus_given INTEGER DEFAULT 0")
        except Exception:
            pass
        try:
            await db.execute("ALTER TABLE users ADD COLUMN ref_is_premium INTEGER DEFAULT 0")
        except Exception:
            pass
        await db.execute("""
            CREATE TABLE IF NOT EXISTS transactions (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id    INTEGER NOT NULL,
                type       TEXT NOT NULL,
                amount     INTEGER NOT NULL,
                method     TEXT DEFAULT NULL,
                comment    TEXT DEFAULT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS withdrawals (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id    INTEGER NOT NULL,
                amount     INTEGER NOT NULL,
                requisites TEXT NOT NULL,
                status     TEXT DEFAULT 'pending',
                admin_id   INTEGER DEFAULT NULL,
                comment    TEXT DEFAULT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        await db.commit()


async def get_user(user_id: int) -> dict | None:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM users WHERE user_id = ?", (user_id,)) as cursor:
            row = await cursor.fetchone()
            return dict(row) if row else None


async def create_user(user_id: int, username: str, full_name: str, ref_id: int = None, is_premium: bool = False):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT OR IGNORE INTO users (user_id, username, full_name, ref_id, ref_is_premium) VALUES (?, ?, ?, ?, ?)",
            (user_id, username, full_name, ref_id, 1 if is_premium else 0)
        )
        await db.commit()


async def update_user(user_id: int, **kwargs):
    fields = ", ".join(f"{k} = ?" for k in kwargs)
    values = list(kwargs.values()) + [user_id]
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(f"UPDATE users SET {fields} WHERE user_id = ?", values)
        await db.commit()


async def get_referrals(ref_id: int) -> list:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM users WHERE ref_id = ?", (ref_id,)) as cursor:
            rows = await cursor.fetchall()
            return [dict(r) for r in rows]


def _get_ref_bonus(is_premium: bool) -> int:
    """Читает размер реферального бонуса из настроек админки."""
    try:
        import json, os
        if os.path.exists("bot_settings.json"):
            with open("bot_settings.json", "r", encoding="utf-8") as f:
                s = json.load(f)
            key = "ref_bonus_premium" if is_premium else "ref_bonus_regular"
            return int(s.get(key, 5000 if is_premium else 2500))
    except Exception:
        pass
    return 5000 if is_premium else 2500


async def give_ref_bonus(referrer_id: int, is_premium: bool, bot, new_user_id: int = None):
    referrer = await get_user(referrer_id)
    if not referrer:
        return
    bonus = _get_ref_bonus(is_premium)
    new_balance = referrer["balance"] + bonus
    new_ref_count = referrer["ref_count"] + 1
    new_ref_earned = referrer["ref_earned"] + bonus
    await update_user(referrer_id, balance=new_balance, ref_count=new_ref_count, ref_earned=new_ref_earned)
    ref_type = "премиум" if is_premium else "обычный"
    comment = f"Реферал ID {new_user_id} ({ref_type})" if new_user_id else f"Реферал ({ref_type})"
    await add_transaction(referrer_id, "ref", bonus, comment=comment)
    try:
        await bot.send_message(
            referrer_id,
            f"✅ <b>Реферальный бонус получен!</b>\n\n"
            f"Ваш реферал выполнил все необходимые задания.\n\n"
            f"├ Тип реферала: <b>{'Премиум' if is_premium else 'Обычный'}</b>\n"
            f"├ ID пользователя: <code>{new_user_id}</code>\n"
            f"╰ Начислено: <b>+{bonus} монет</b>\n\n"
            f"Новый баланс: <b>{new_balance} монет</b>",
            parse_mode="HTML"
        )
    except Exception:
        pass


# ── Транзакции ────────────────────────────────────────────────────────────────
async def add_transaction(user_id: int, type_: str, amount: int, method: str = None, comment: str = None):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT INTO transactions (user_id, type, amount, method, comment) VALUES (?, ?, ?, ?, ?)",
            (user_id, type_, amount, method, comment)
        )
        await db.commit()


async def get_user_transactions(user_id: int, limit: int = 20) -> list:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT * FROM transactions WHERE user_id = ? ORDER BY created_at DESC LIMIT ?",
            (user_id, limit)
        ) as cursor:
            return [dict(r) for r in await cursor.fetchall()]


# ── Заявки на вывод ───────────────────────────────────────────────────────────
async def create_withdrawal(user_id: int, amount: int, requisites: str) -> int:
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            "INSERT INTO withdrawals (user_id, amount, requisites) VALUES (?, ?, ?)",
            (user_id, amount, requisites)
        )
        await db.commit()
        return cursor.lastrowid


async def get_pending_withdrawals() -> list:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT w.*, u.username, u.full_name FROM withdrawals w "
            "LEFT JOIN users u ON w.user_id = u.user_id "
            "WHERE w.status = 'pending' ORDER BY w.created_at ASC"
        ) as cursor:
            return [dict(r) for r in await cursor.fetchall()]


async def get_all_withdrawals(limit: int = 50) -> list:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT w.*, u.username, u.full_name FROM withdrawals w "
            "LEFT JOIN users u ON w.user_id = u.user_id "
            "ORDER BY w.created_at DESC LIMIT ?",
            (limit,)
        ) as cursor:
            return [dict(r) for r in await cursor.fetchall()]


async def update_withdrawal(withdrawal_id: int, status: str, admin_id: int, comment: str = None):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "UPDATE withdrawals SET status=?, admin_id=?, comment=?, updated_at=CURRENT_TIMESTAMP WHERE id=?",
            (status, admin_id, comment, withdrawal_id)
        )
        await db.commit()


async def get_withdrawal_by_id(withdrawal_id: int) -> dict | None:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM withdrawals WHERE id = ?", (withdrawal_id,)) as cursor:
            row = await cursor.fetchone()
            return dict(row) if row else None


# ── Статистика / список пользователей ────────────────────────────────────────
async def get_all_users(limit: int = 50, offset: int = 0) -> list:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT * FROM users ORDER BY balance DESC LIMIT ? OFFSET ?",
            (limit, offset)
        ) as cursor:
            return [dict(r) for r in await cursor.fetchall()]


async def get_users_count() -> int:
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT COUNT(*) FROM users") as cursor:
            row = await cursor.fetchone()
            return row[0]


async def get_total_stats() -> dict:
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT COUNT(*), SUM(balance), SUM(deposited), SUM(games_played), SUM(turnover) FROM users"
        ) as cursor:
            row = await cursor.fetchone()
            return {
                "users": row[0] or 0,
                "total_balance": row[1] or 0,
                "total_deposited": row[2] or 0,
                "total_games": row[3] or 0,
                "total_turnover": row[4] or 0,
            }


async def search_user(query: str) -> dict | None:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        if query.lstrip("-").isdigit():
            async with db.execute("SELECT * FROM users WHERE user_id = ?", (int(query),)) as cursor:
                row = await cursor.fetchone()
                if row:
                    return dict(row)
        clean = query.lstrip("@")
        async with db.execute("SELECT * FROM users WHERE username = ?", (clean,)) as cursor:
            row = await cursor.fetchone()
            return dict(row) if row else None


# ── Реферальная система с условием заданий ────────────────────────────────────

def _get_ref_tasks_required() -> int:
    """Читает кол-во заданий для засчёта реферала из настроек (0–5)."""
    try:
        import json, os
        if os.path.exists("bot_settings.json"):
            with open("bot_settings.json", "r", encoding="utf-8") as f:
                s = json.load(f)
            return int(s.get("ref_tasks_required", 0))
    except Exception:
        pass
    return 0


async def check_and_give_ref_bonus(user_id: int, bot) -> bool:
    """
    Вызывается при завершении очередного задания.
    Проверяет:
      1. У пользователя есть ref_id (он пришёл по реф. ссылке)
      2. Реф. бонус ещё не выдавался (ref_bonus_given == 0)
      3. tasks_done >= ref_tasks_required
    Если всё ок — выдаёт бонус реферреру.
    Возвращает True если бонус был выдан.
    """
    user = await get_user(user_id)
    if not user:
        return False

    ref_id = user.get("ref_id")
    if not ref_id:
        return False

    # Проверяем флаг — бонус уже выдавался?
    if user.get("ref_bonus_given", 0):
        return False

    tasks_done = user.get("tasks_done", 0)
    required = _get_ref_tasks_required()

    if tasks_done < required:
        return False

    # Определяем is_premium по наличию записи (нет в БД — берём False)
    # Для корректной работы нужен is_premium при регистрации — хранится в ref_premium поле
    is_premium = bool(user.get("ref_is_premium", 0))

    # Выдаём бонус реферреру
    await give_ref_bonus(ref_id, is_premium, bot, new_user_id=user_id)

    # Ставим флаг что бонус уже выдан
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "UPDATE users SET ref_bonus_given = 1 WHERE user_id = ?",
            (user_id,)
        )
        await db.commit()

    return True


async def get_referrals_with_stats(ref_id: int) -> list:
    """Список рефералов с кол-вом заданий и статусом бонуса."""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT user_id, username, full_name, tasks_done, ref_bonus_given, created_at "
            "FROM users WHERE ref_id = ? ORDER BY created_at DESC",
            (ref_id,)
        ) as cursor:
            rows = await cursor.fetchall()
            return [dict(r) for r in rows]


async def get_all_ref_transactions(limit: int = 100, offset: int = 0) -> list:
    """Все реферальные транзакции для админки."""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT t.*, u.username, u.full_name "
            "FROM transactions t "
            "LEFT JOIN users u ON t.user_id = u.user_id "
            "WHERE t.type = 'ref' "
            "ORDER BY t.created_at DESC LIMIT ? OFFSET ?",
            (limit, offset)
        ) as cursor:
            return [dict(r) for r in await cursor.fetchall()]
