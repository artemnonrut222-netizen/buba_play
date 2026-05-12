"""
handlers/admin/sections_text.py

Тексты всех разделов бота — редактируются прямо в этом файле.
"""

import re
from aiogram import Router
from aiogram.types import Message, MessageEntity
from aiogram.filters import Filter

from handlers.admin.settings import get_all_admin_ids

router = Router()

# ══════════════════════════════════════════════════════════════════════════════
#  ТЕКСТЫ РАЗДЕЛОВ — редактируй здесь
# ══════════════════════════════════════════════════════════════════════════════

SECTIONS = {
    # ── Главное меню ──────────────────────────────────────────────────────────
    "start": {
        "label": "🏠 Главное меню (/start)",
        "vars": {},
        "default": "<tg-emoji emoji-id=\"5404671697213215308\">⭐</tg-emoji> Добро пожаловать в Буба",
    },
    "start_ref": {
        "label": "🔗 Главное меню (новый реферал)",
        "vars": {},
        "default": "<tg-emoji emoji-id=\"5404671697213215308\">⭐</tg-emoji> Добро пожаловать в Буба",
    },
    "profile": {
        "label": "👤 Профиль",
        "vars": {
            "{name}": "Имя пользователя",
            "{balance}": "Текущий баланс монет",
            "{deposited}": "Сумма всех пополнений",
            "{games_played}": "Количество сыгранных игр",
            "{max_bet}": "Максимальная ставка за всё время",
            "{min_bet}": "Минимальная ставка за всё время",
            "{turnover}": "Общий оборот (сумма всех ставок)",
            "{ref_count}": "Количество приглашённых рефералов",
            "{ref_earned}": "Заработано монет с рефералов",
        },
        "default": (
            '<tg-emoji emoji-id="5445221832074483553">👤</tg-emoji> <b>Профиль</b>\n\n'
            '<tg-emoji emoji-id="5422683699130933153">🪪</tg-emoji> <b>Информация</b>\n'
            "├ ID: {user_id}\n"
            "╰ Сыграно игр: <b>{games_played}</b>\n\n"
            '<tg-emoji emoji-id="5312441427764989435">💰</tg-emoji> <b>Финансы</b>\n'
            "├ Баланс: <b>{balance}</b> Монет\n"
            "╰ Пополнено: <b>{deposited}</b> Монет\n\n"
            '<tg-emoji emoji-id="5438480588845652367">🎮</tg-emoji> <b>Игры</b>\n'
            "├ Макс. ставка: <b>{max_bet}</b> монет\n"
            "├ Мин. ставка: <b>{min_bet}</b> монет\n"
            "╰ Оборот: <b>{turnover}</b> монет\n\n"
            '<tg-emoji emoji-id="5443127283898405358">⬇️</tg-emoji> Используй кнопки ниже'
        ),
    },
    "history_empty": {
        "label": "📊 История операций (пусто)",
        "vars": {
            "{name}": "Имя пользователя",
        },
        "default": "📊 <b>История операций</b>\n\n<i>Операций пока нет.</i>",
    },
    "ref_system": {
        "label": "🔗 Реферальная система",
        "vars": {
            "{name}": "Имя пользователя",
            "{balance}": "Текущий баланс",
            "{ref_count}": "Количество рефералов",
            "{ref_earned}": "Монет заработано с рефералов",
            "{ref_link}": "Реферальная ссылка пользователя",
            "{ref_bonus_regular}": "Бонус за обычного реферала (монеты)",
            "{ref_bonus_premium}": "Бонус за реферала с Telegram Premium",
            "{ref_tasks_required}": "Кол-во заданий реферала для получения бонуса",
        },
        "default": (
            "Приглашай друзей и получай награду после выполнения {ref_tasks_required} заданий\n\n"
            "Как это работает:\n"
            "1. Друг переходит по вашей ссылке\n"
            "2. Выполняет задания\n"
            "3. Вам приходит награда за друга\n\n"
            "Награды:\n"
            "├ Обычный реферал — {ref_bonus_regular} монет\n"
            "╰ Реферал с Premium — {ref_bonus_premium} монет\n\n"
            "Ваша статистика:\n"
            "├ Приглашено: {ref_count} чел.\n"
            "╰ Заработано: {ref_earned} монет\n\n"
            "Ваша реферальная ссылка:\n"
            "<code>{ref_link}</code>"
        ),
    },
    "bonus_ready": {
        "label": "🎁 Бонус — доступен",
        "vars": {
            "{name}": "Имя пользователя",
            "{balance}": "Новый баланс после начисления",
            "{bonus_amount}": "Размер начисленного бонуса",
        },
        "default": (
            "🟢 <b>Ежедневный бонус</b>\n\n"
            "━━━━━━━━━━━━━━━━━━━━━\n"
            "✅ Ты получил <b>+{bonus_amount} монет!</b>\n"
            "╰ Баланс: <b>{balance} монет</b>\n"
            "━━━━━━━━━━━━━━━━━━━━━\n"
            "⏳ Следующий бонус через 24 часа"
        ),
    },
    "bonus_wait": {
        "label": "🎁 Бонус — уже получен",
        "vars": {
            "{name}": "Имя пользователя",
            "{balance}": "Текущий баланс",
            "{hours}": "Часов до следующего бонуса",
            "{minutes}": "Минут до следующего бонуса",
        },
        "default": (
            "🟢 <b>Ежедневный бонус</b>\n\n"
            "━━━━━━━━━━━━━━━━━━━━━\n"
            "⏳ Бонус уже получен!\n"
            "╰ Следующий через: <b>{hours}ч {minutes}мин</b>\n"
            "━━━━━━━━━━━━━━━━━━━━━"
        ),
    },
    "help": {
        "label": "🆘 Помощь (главная)",
        "vars": {"{name}": "Имя пользователя"},
        "default": "🎁 <b>Помощь</b>\n\n━━━━━━━━━━━━━━━━━━━━━\nВыбери раздел:",
    },
    "help_support": {
        "label": "🛠 Поддержка",
        "vars": {"{name}": "Имя пользователя"},
        "default": (
            "🛠 <b>Поддержка</b>\n\n"
            "━━━━━━━━━━━━━━━━━━━━━\n"
            "По всем вопросам обращайся:\n"
            "╰ @support\n"
            "━━━━━━━━━━━━━━━━━━━━━"
        ),
    },
    "help_commands": {
        "label": "📋 Команды",
        "vars": {"{name}": "Имя пользователя"},
        "default": (
            "📋 <b>Команды бота</b>\n\n"
            "━━━━━━━━━━━━━━━━━━━━━\n"
            "🔧 <b>Основные:</b>\n"
            "├ /start — главное меню\n"
            "├ /б — проверить баланс\n"
            "╰ /дать [сумма] — перевести монеты (ответом на сообщение)\n\n"
            "🎮 <b>Игры (только в чате):</b>\n"
            "├ /кости [ставка] [б/м/чет/нечет/1-6] — броска кубика\n"
            "├ /башня [ставка] [мин в ряду] — башня с минами\n"
            "├ /мины [ставка] [кол-во мин] — поле с минами\n"
            "╰ /слоты [ставка] — игровые слоты\n"
            "━━━━━━━━━━━━━━━━━━━━━"
        ),
    },
    "tasks": {
        "label": "📋 Задание (активное)",
        "vars": {
            "{name}": "Имя пользователя",
            "{balance}": "Текущий баланс",
            "{reward}": "Размер награды за выполнение",
            "{action}": "Текст задания (что нужно сделать)",
        },
        "default": (
            '<tg-emoji emoji-id="5325547803936572038">✨</tg-emoji> <b>Новое задание!</b> <tg-emoji emoji-id="5325547803936572038">✨</tg-emoji>\n\n'
            "• {action}\n\n"
            'Награда: <b>{reward}</b> <tg-emoji emoji-id="5199552030615558774">🪙</tg-emoji>\n\n'
            "После выполнения жми «✅ Подтвердить запуск»"
        ),
    },
    "tasks_done": {
        "label": "📋 Задания выполнены",
        "vars": {
            "{name}": "Имя пользователя",
            "{balance}": "Новый баланс после начисления",
            "{reward}": "Начисленная награда",
        },
        "default": "🎉 Все задания выполнены — отличная работа!\n\n🪙 Начислено: <b>+{reward} монет</b>",
    },
    "deposit": {
        "label": "💳 Пополнение баланса",
        "vars": {
            "{name}": "Имя пользователя",
            "{balance}": "Текущий баланс",
            "{stars_rate}": "Монет за 1 звезду Telegram",
            "{crypto_rate}": "Монет за 1 USDT",
        },
        "default": (
            "💳 <b>Пополнение баланса</b>\n"
            "━━━━━━━━━━━━━━━━━━━━━\n"
            "⭐ 1 звезда = <b>{stars_rate} монет</b>\n"
            "💎 1 USDT = <b>{crypto_rate} монет</b>\n"
            "━━━━━━━━━━━━━━━━━━━━━\n"
            "Выбери способ оплаты:"
        ),
    },
    "deposit_stars": {
        "label": "⭐ Пополнение звёздами",
        "vars": {
            "{name}": "Имя пользователя",
            "{balance}": "Текущий баланс",
            "{stars_rate}": "Монет за 1 звезду",
        },
        "default": (
            "⭐ <b>Оплата звёздами</b>\n\n"
            "Курс: <b>1 ⭐ = {stars_rate} монет</b>\n\n"
            "Введи количество звёзд для оплаты (минимум 1):"
        ),
    },
    "deposit_crypto": {
        "label": "💎 Пополнение крипто",
        "vars": {
            "{name}": "Имя пользователя",
            "{balance}": "Текущий баланс",
            "{crypto_rate}": "Монет за 1 USDT",
        },
        "default": (
            "💎 <b>Оплата через CryptoBot</b>\n\n"
            "Курс: <b>1 USDT = {crypto_rate} монет</b>\n\n"
            "Введи сумму в USDT (например: 1 или 2.5):"
        ),
    },
    "deposit_ok": {
        "label": "✅ Пополнение прошло",
        "vars": {
            "{name}": "Имя пользователя",
            "{balance}": "Новый баланс",
            "{coins}": "Количество начисленных монет",
        },
        "default": "✅ <b>Оплата прошла!</b>\n\n╰ Начислено: <b>+{coins}</b> монет 💰",
    },
    "withdraw": {
        "label": "💸 Вывод средств",
        "vars": {
            "{name}": "Имя пользователя",
            "{balance}": "Текущий баланс",
            "{min_withdraw}": "Минимальная сумма вывода",
        },
        "default": (
            '<tg-emoji emoji-id="5258203794772085854">💸</tg-emoji> <b>Вывод средств</b>\n\n'
            "Курс обмена:\n"
            "5000 монет - 60000 PR Gram\n"
            "5000 монет - 30000 Gram\n"
            "5000 монет - 30 Stars\n"
            "5000 монет - 0.5 USDT\n\n"
            '<tg-emoji emoji-id="5447644880824181073">📌</tg-emoji> Минимальная сумма вывода: <b>{min_withdraw}</b> монет\n\n'
            "Выбери на что ты хочешь обменять свои монеты:"
        ),
    },
    "withdraw_sent": {
        "label": "✅ Заявка на вывод отправлена",
        "vars": {
            "{name}": "Имя пользователя",
            "{balance}": "Остаток после вывода",
            "{amount}": "Запрошенная сумма вывода",
        },
        "default": (
            "✅ <b>Заявка отправлена!</b>\n\n"
            "╰ Сумма: <b>{amount}</b> монет\n\n"
            "⏳ Ожидай обработки администратором."
        ),
    },
    "bot_connect": {
        "label": "🤖 Подключить бота",
        "vars": {"{name}": "Имя пользователя"},
        "default": "🤖 <b>Подключить бота</b>\n\n<i>Раздел в разработке...</i>",
    },

    # ══════════════════════════════════════════════════════════════════════════
    #  ИГРЫ
    # ══════════════════════════════════════════════════════════════════════════

    "games_mines_help": {
        "label": "💣 Мины — инструкция",
        "vars": {},
        "default": (
            '<tg-emoji emoji-id="5469654973308476699">💣</tg-emoji> <b>ИГРА В МИНЫ</b>\n'
            "━━━━━━━━━━━━━━━━━━━━━\n"
            '<tg-emoji emoji-id="5334875493650967463">📌</tg-emoji> Использование: <code>/мины [ставка] [кол-во мин]</code>\n\n'
            "<b>Правила:</b>\n"
            "├ Поле 5×5 со спрятанными минами.\n"
            "├ Каждая безопасная клетка увеличивает коэффициент.\n"
            "╰ Забери выигрыш вовремя, иначе всё взорвётся!\n\n"
            '<tg-emoji emoji-id="5341715473882955310">⚙️</tg-emoji> <b>Параметры:</b>\n'
            "├ Мин на поле: <b>от 3 до 24</b>\n"
            '<tg-emoji emoji-id="5362079447136610876">▶️</tg-emoji> Пример: <code>/мины 500 5</code>'
        ),
    },
    "games_mines_play": {
        "label": "💣 Мины — игровое поле",
        "vars": {
            "{user_link}": "Ссылка на игрока",
            "{bet}": "Размер ставки в монетах",
            "{mines}": "Количество мин на поле",
            "{current_mult}": "Текущий множитель (например: 1.5x)",
            "{next_mult}": "Множитель при следующем открытии клетки",
            "{potential}": "Потенциальный выигрыш (ставка × множитель)",
        },
        "default": (
            "💣 <b>МИНЫ</b>\n"
            "━━━━━━━━━━━━━━━━━━━━━\n"
            "👤 Игрок: {user_link}\n"
            "├ Ставка: <b>{bet}</b> монет\n"
            "├ Мин на поле: <b>{mines}</b>\n"
            "├ Текущий X: <b>{current_mult}x</b>\n"
            "├ Следующий X: <b>{next_mult}x</b>\n"
            "╰ Потенциальный выигрыш: <b>{potential}</b> монет\n"
            "━━━━━━━━━━━━━━━━━━━━━\n"
            "⬇️ Открывай клетки — но не нарвись на мину!"
        ),
    },
    "games_mines_win": {
        "label": "💣 Мины — победа (все клетки)",
        "vars": {
            "{user_link}": "Ссылка на игрока",
            "{winnings}": "Итоговая сумма выигрыша",
        },
        "default": (
            '<tg-emoji emoji-id="5469654973308476699">💣</tg-emoji> <b>МИНЫ</b>\n'
            "━━━━━━━━━━━━━━━━━━━━━\n"
            '<tg-emoji emoji-id="5206607081334906820">✅</tg-emoji> {user_link} — Ты открыл все клетки!\n'
            "╰ Выигрыш: <b>+{winnings}</b> монет 🎉\n"
            "━━━━━━━━━━━━━━━━━━━━━"
        ),
    },
    "games_mines_cashout": {
        "label": "💣 Мины — забрал выигрыш",
        "vars": {
            "{user_link}": "Ссылка на игрока",
            "{opened}": "Количество открытых клеток",
            "{mult}": "Итоговый множитель",
            "{winnings}": "Полученная сумма",
        },
        "default": (
            '<tg-emoji emoji-id="5469654973308476699">💣</tg-emoji> <b>МИНЫ</b>\n'
            "━━━━━━━━━━━━━━━━━━━━━\n"
            '<tg-emoji emoji-id="5206607081334906820">✅</tg-emoji> {user_link} — Выигрыш забран!\n'
            "├ Открыто клеток: <b>{opened}</b>\n"
            "├ Коэффициент: <b>{mult}x</b>\n"
            "╰ Получено: <b>+{winnings}</b> монет 💰\n"
            "━━━━━━━━━━━━━━━━━━━━━"
        ),
    },
    "games_mines_lose": {
        "label": "💣 Мины — взрыв (проигрыш)",
        "vars": {
            "{user_link}": "Ссылка на игрока",
            "{bet}": "Размер проигранной ставки",
        },
        "default": (
            '<tg-emoji emoji-id="5469654973308476699">💣</tg-emoji> <b>МИНЫ</b>\n'
            "━━━━━━━━━━━━━━━━━━━━━\n"
            '<tg-emoji emoji-id="5210952531676504517">❌</tg-emoji> {user_link} — Попал на мину! Игра окончена.\n'
            "╰ Ставка <b>{bet}</b> монет сгорела 🔥\n"
            "━━━━━━━━━━━━━━━━━━━━━"
        ),
    },
    "games_tower_help": {
        "label": "🏰 Башня — инструкция",
        "vars": {},
        "default": (
            '<tg-emoji emoji-id="5832329867277900323">🏰</tg-emoji> <b>ИГРА В БАШНЮ</b>\n'
            "━━━━━━━━━━━━━━━━━━━━━\n"
            '<tg-emoji emoji-id="5334875493650967463">📌</tg-emoji> Использование: <code>/башня [ставка] [мин в ряду]</code>\n\n'
            "<b>Правила:</b>\n"
            "├ Поднимайся по уровням башни (всего 10).\n"
            "├ В каждом ряду спрятаны мины.\n"
            "╰ Чем выше поднимешься — тем больше выигрыш!\n\n"
            '<tg-emoji emoji-id="5341715473882955310">⚙️</tg-emoji> <b>Параметры:</b>\n'
            "├ Мин в ряду: <b>от 1 до 4</b>\n"
            '<tg-emoji emoji-id="5362079447136610876">▶️</tg-emoji> Пример: <code>/башня 100 2</code>'
        ),
    },
    "games_tower_play": {
        "label": "🏰 Башня — игровое поле",
        "vars": {
            "{user_link}": "Ссылка на игрока",
            "{bet}": "Размер ставки в монетах",
            "{mines_pr}": "Количество мин в каждом ряду",
            "{level}": "Текущий пройденный уровень",
            "{total}": "Всего уровней в башне",
            "{current_mult}": "Текущий множитель выигрыша",
            "{next_mult}": "Множитель следующего уровня",
            "{potential}": "Потенциальный выигрыш прямо сейчас",
        },
        "default": (
            "🏰 <b>БАШНЯ</b>\n"
            "━━━━━━━━━━━━━━━━━━━━━\n"
            "👤 Игрок: {user_link}\n"
            "├ Ставка: <b>{bet}</b> монет\n"
            "├ Мин в ряду: <b>{mines_pr}</b>\n"
            "├ Уровень: <b>{level}/{total}</b>\n"
            "├ Текущий X: <b>{current_mult}x</b>\n"
            "├ Следующий X: <b>{next_mult}x</b>\n"
            "╰ Потенциальный выигрыш: <b>{potential}</b> монет\n"
            "━━━━━━━━━━━━━━━━━━━━━\n"
            "⬇️ Выбери ячейку на нижнем активном ряду!"
        ),
    },
    "games_tower_win": {
        "label": "🏰 Башня — все уровни пройдены",
        "vars": {
            "{user_link}": "Ссылка на игрока",
            "{winnings}": "Итоговый выигрыш",
        },
        "default": (
            '<tg-emoji emoji-id="5832329867277900323">🏰</tg-emoji> <b>БАШНЯ</b>\n'
            "━━━━━━━━━━━━━━━━━━━━━\n"
            '<tg-emoji emoji-id="5206607081334906820">✅</tg-emoji> {user_link} — Башня покорена!\n'
            "╰ Выигрыш: <b>+{winnings}</b> монет 🎉\n"
            "━━━━━━━━━━━━━━━━━━━━━"
        ),
    },
    "games_tower_cashout": {
        "label": "🏰 Башня — забрал выигрыш",
        "vars": {
            "{user_link}": "Ссылка на игрока",
            "{level}": "Количество пройденных уровней",
            "{total}": "Всего уровней в башне",
            "{mult}": "Итоговый множитель",
            "{winnings}": "Полученная сумма",
        },
        "default": (
            '<tg-emoji emoji-id="5832329867277900323">🏰</tg-emoji> <b>БАШНЯ</b>\n'
            "━━━━━━━━━━━━━━━━━━━━━\n"
            '<tg-emoji emoji-id="5206607081334906820">✅</tg-emoji> {user_link} — Выигрыш забран!\n'
            "├ Пройдено уровней: <b>{level}/{total}</b>\n"
            "├ Коэффициент: <b>{mult}x</b>\n"
            "╰ Получено: <b>+{winnings}</b> монет 💰\n"
            "━━━━━━━━━━━━━━━━━━━━━"
        ),
    },
    "games_tower_lose": {
        "label": "🏰 Башня — взрыв (проигрыш)",
        "vars": {
            "{user_link}": "Ссылка на игрока",
            "{level}": "Уровень на котором взорвался",
            "{bet}": "Размер проигранной ставки",
        },
        "default": (
            '<tg-emoji emoji-id="5832329867277900323">🏰</tg-emoji> <b>БАШНЯ</b>\n'
            "━━━━━━━━━━━━━━━━━━━━━\n"
            '<tg-emoji emoji-id="5210952531676504517">❌</tg-emoji> {user_link} — Наступил на мину! Башня разрушена.\n'
            "├ Уровень: <b>{level}</b>\n"
            "╰ Ставка <b>{bet}</b> монет сгорела 🔥\n"
            "━━━━━━━━━━━━━━━━━━━━━"
        ),
    },
    "games_dice_help": {
        "label": "🎲 Кости — инструкция",
        "vars": {},
        "default": (
            '<tg-emoji emoji-id="5972061723400605896">🎲</tg-emoji> <b>ИГРА В КОСТИ</b>\n'
            "━━━━━━━━━━━━━━━━━━━━━\n"
            '<tg-emoji emoji-id="5334875493650967463">📌</tg-emoji> Использование: <code>/кости [ставка] [тип]</code>\n\n'
            "<b>Типы ставок:</b>\n"
            "├ <code>б</code> — Больше (4–6) (x1.9)\n"
            "├ <code>м</code> — Меньше (1–3) (x1.9)\n"
            "├ <code>чет</code> / <code>нечет</code> (x1.9)\n"
            "╰ <code>1–6</code> — Точное число (x5.0)\n\n"
            '<tg-emoji emoji-id="5362079447136610876">▶️</tg-emoji> Пример: <code>/кости 100 чет</code>'
        ),
    },
    "games_dice_win": {
        "label": "🎲 Кости — победа",
        "vars": {
            "{value}": "Выпавшее число на кубике (1-6)",
            "{winnings}": "Сумма выигрыша",
            "{user_link}": "Ссылка на игрока",
        },
        "default": (
            '<tg-emoji emoji-id="5972061723400605896">🎲</tg-emoji> <b>КОСТИ</b>\n'
            "━━━━━━━━━━━━━━━━━━━━━\n"
            '<tg-emoji emoji-id="5206607081334906820">✅</tg-emoji> {user_link} — Победа! Ставка сыграла.\n'
            "├ Выпало число: <b>{value}</b>\n"
            "╰ Выигрыш: <b>+{winnings}</b> монет 🎉"
        ),
    },
    "games_dice_lose": {
        "label": "🎲 Кости — проигрыш",
        "vars": {
            "{value}": "Выпавшее число на кубике (1-6)",
            "{bet}": "Размер проигранной ставки",
            "{user_link}": "Ссылка на игрока",
        },
        "default": (
            '<tg-emoji emoji-id="5972061723400605896">🎲</tg-emoji> <b>КОСТИ</b>\n'
            "━━━━━━━━━━━━━━━━━━━━━\n"
            '<tg-emoji emoji-id="5210952531676504517">❌</tg-emoji> {user_link} — Кубик выпал не в твою пользу.\n'
            "├ Выпало число: <b>{value}</b>\n"
            "╰ Ставка <b>{bet}</b> монет сгорела 🔥"
        ),
    },
    "games_slots_help": {
        "label": "🎰 Слоты — инструкция",
        "vars": {},
        "default": (
            '<tg-emoji emoji-id="5438480588845652367">🎰</tg-emoji> <b>ИГРА В СЛОТЫ</b>\n'
            "━━━━━━━━━━━━━━━━━━━━━\n"
            '<tg-emoji emoji-id="5334875493650967463">📌</tg-emoji> Использование: <code>/слоты [ставка]</code>\n\n'
            "<b>Комбинации:</b>\n"
            "├ 🎰 <b>777</b> — Джекпот! (x5.0)\n"
            "├ 🍒 Любые три одинаковых — (x2.0)\n"
            "╰ Всё остальное — проигрыш\n\n"
            '<tg-emoji emoji-id="5362079447136610876">▶️</tg-emoji> Пример: <code>/слоты 1000</code>'
        ),
    },
    "games_slots_win_jackpot": {
        "label": "🎰 Слоты — джекпот 777",
        "vars": {
            "{user_link}": "Ссылка на игрока",
            "{bet}": "Ставка",
            "{winnings}": "Выигрыш",
            "{s1}": "Символ 1",
            "{s2}": "Символ 2",
            "{s3}": "Символ 3",
        },
        "default": (
            '<tg-emoji emoji-id="5438480588845652367">🎰</tg-emoji> <b>СЛОТЫ</b>\n'
            "━━━━━━━━━━━━━━━━━━━━━\n"
            "{user_link} крутит барабан...\n\n"
            "┌ {s1} | {s2} | {s3} ┐\n\n"
            '<tg-emoji emoji-id="5206607081334906820">✅</tg-emoji> <b>ДЖЕКПОТ! 777!</b>\n'
            "╰ Выигрыш: <b>+{winnings}</b> монет 🎉"
        ),
    },
    "games_slots_win_triple": {
        "label": "🎰 Слоты — тройная комбинация",
        "vars": {
            "{user_link}": "Ссылка на игрока",
            "{bet}": "Ставка",
            "{winnings}": "Выигрыш",
            "{s1}": "Символ 1",
            "{s2}": "Символ 2",
            "{s3}": "Символ 3",
        },
        "default": (
            '<tg-emoji emoji-id="5438480588845652367">🎰</tg-emoji> <b>СЛОТЫ</b>\n'
            "━━━━━━━━━━━━━━━━━━━━━\n"
            "{user_link} крутит барабан...\n\n"
            "┌ {s1} | {s2} | {s3} ┐\n\n"
            '<tg-emoji emoji-id="5206607081334906820">✅</tg-emoji> <b>Комбинация!</b> Джекпот! Комбинация принесла выигрыш.\n'
            "╰ Выигрыш: <b>+{winnings}</b> монет 🎉"
        ),
    },
    "games_slots_lose": {
        "label": "🎰 Слоты — проигрыш",
        "vars": {
            "{user_link}": "Ссылка на игрока",
            "{bet}": "Ставка",
            "{s1}": "Символ 1",
            "{s2}": "Символ 2",
            "{s3}": "Символ 3",
        },
        "default": (
            '<tg-emoji emoji-id="5438480588845652367">🎰</tg-emoji> <b>СЛОТЫ</b>\n'
            "━━━━━━━━━━━━━━━━━━━━━\n"
            "{user_link} крутит барабан...\n\n"
            "┌ {s1} | {s2} | {s3} ┐\n\n"
            '<tg-emoji emoji-id="5210952531676504517">❌</tg-emoji> Неудачный спин. Попробуй снова!\n'
            "╰ Ставка <b>{bet}</b> монет сгорела 🔥"
        ),
    },
}


# ══════════════════════════════════════════════════════════════════════════════
#  ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ
# ══════════════════════════════════════════════════════════════════════════════

def get_section_text(key: str) -> str:
    """Возвращает текст раздела из SECTIONS."""
    return SECTIONS.get(key, {}).get("default", "")


def render_text(key: str, **kwargs) -> str:
    """Подставляет переменные в текст раздела."""
    text = get_section_text(key)
    for k, v in kwargs.items():
        text = text.replace("{" + k + "}", str(v))
    return text


def parse_html_to_entities(html: str) -> tuple[str, list]:
    """
    Конвертирует HTML (<b>, <i>, <a>, <tg-emoji>, <blockquote> и др.)
    в (чистый_текст, [MessageEntity]).
    Используется вместо parse_mode="HTML" чтобы поддерживать прем-эмодзи и цитаты.
    """
    TAG_MAP = {
        'b': 'bold', 'strong': 'bold',
        'i': 'italic', 'em': 'italic',
        'u': 'underline',
        's': 'strikethrough', 'del': 'strikethrough',
        'code': 'code',
        'pre': 'pre',
        'tg-spoiler': 'spoiler',
        'blockquote': 'blockquote',
    }
    HTML_ESCAPES = {'&amp;': '&', '&lt;': '<', '&gt;': '>', '&quot;': '"', '&#39;': "'"}

    def utf16_len(s: str) -> int:
        return len(s.encode('utf-16-le')) // 2

    result_text = ''
    raw_entities = []
    stack = []
    i = 0

    while i < len(html):
        if html[i] == '<':
            end = html.find('>', i)
            if end == -1:
                result_text += html[i]
                i += 1
                continue
            tag_content = html[i+1:end]
            i = end + 1

            if tag_content.startswith('/'):
                tag_name = tag_content[1:].strip().lower()
                for j in range(len(stack) - 1, -1, -1):
                    if stack[j][0] == tag_name:
                        _, start_off, attrs = stack.pop(j)
                        length = utf16_len(result_text) - start_off
                        if length > 0:
                            raw_entities.append({'offset': start_off, 'length': length, **attrs})
                        break
            else:
                parts = tag_content.split(None, 1)
                tag_name = parts[0].lower().rstrip('/')
                attrs_str = parts[1] if len(parts) > 1 else ''
                attrs = {}

                if tag_name == 'tg-emoji':
                    m = re.search(r'emoji-id=["\'\']?(\d+)', attrs_str)
                    if m:
                        attrs['type'] = 'custom_emoji'
                        attrs['custom_emoji_id'] = m.group(1)
                elif tag_name == 'a':
                    m = re.search(r'href=["\'\']?([^"\'\'>\s]+)', attrs_str)
                    if m:
                        attrs['type'] = 'text_link'
                        attrs['url'] = m.group(1)
                elif tag_name in TAG_MAP:
                    attrs['type'] = TAG_MAP[tag_name]
                else:
                    continue

                if attrs:
                    stack.append((tag_name, utf16_len(result_text), attrs))

        elif html[i] == '&':
            end = html.find(';', i)
            if end != -1 and end - i < 10:
                esc = html[i:end+1]
                result_text += HTML_ESCAPES.get(esc, esc)
                i = end + 1
            else:
                result_text += html[i]
                i += 1
        else:
            result_text += html[i]
            i += 1

    raw_entities.sort(key=lambda e: e['offset'])

    entities = []
    for e in raw_entities:
        etype = e.get('type')
        if not etype:
            continue
        kw = {'type': etype, 'offset': e['offset'], 'length': e['length']}
        if 'custom_emoji_id' in e:
            kw['custom_emoji_id'] = e['custom_emoji_id']
        if 'url' in e:
            kw['url'] = e['url']
        try:
            entities.append(MessageEntity(**kw))
        except Exception:
            pass

    return result_text, entities


def _needs_entities(text: str) -> bool:
    """Нужно ли отправлять через entities вместо parse_mode=HTML."""
    return bool(re.search(r'<(tg-emoji|blockquote|a[\s>]|b>|/b>|i>|/i>|u>|s>|code>|pre>|tg-spoiler)', text))


def render_text_with_entities(key: str, **kwargs) -> tuple[str, list]:
    raw = render_text(key, **kwargs)
    return parse_html_to_entities(raw)


# Обратная совместимость
def parse_tg_emoji_entities(text: str) -> tuple[str, list]:
    return parse_html_to_entities(text)


async def safe_answer(msg, text: str, reply_markup=None, **kwargs):
    """answer() с поддержкой любого форматирования."""
    try:
        if _needs_entities(text):
            clean, ents = parse_html_to_entities(text)
            await msg.answer(clean, entities=ents or None, reply_markup=reply_markup, **kwargs)
        else:
            await msg.answer(text, parse_mode="HTML", reply_markup=reply_markup, **kwargs)
    except Exception:
        try:
            clean = re.sub(r'<[^>]+>', '', text)
            await msg.answer(clean, reply_markup=reply_markup)
        except Exception:
            pass


async def safe_edit(msg, text: str, reply_markup=None, **kwargs):
    """edit_text() с поддержкой любого форматирования."""
    try:
        if _needs_entities(text):
            clean, ents = parse_html_to_entities(text)
            await msg.edit_text(clean, entities=ents or None, reply_markup=reply_markup, **kwargs)
        else:
            await msg.edit_text(text, parse_mode="HTML", reply_markup=reply_markup, **kwargs)
    except Exception:
        try:
            clean = re.sub(r'<[^>]+>', '', text)
            await msg.edit_text(clean, reply_markup=reply_markup)
        except Exception:
            pass


async def safe_answer_photo(msg, photo, text: str, reply_markup=None, **kwargs):
    """answer_photo() с поддержкой любого форматирования."""
    try:
        if _needs_entities(text):
            clean, ents = parse_html_to_entities(text)
            await msg.answer_photo(photo, caption=clean,
                                   caption_entities=ents or None, reply_markup=reply_markup, **kwargs)
        else:
            await msg.answer_photo(photo, caption=text, parse_mode="HTML",
                                   reply_markup=reply_markup, **kwargs)
    except Exception:
        try:
            clean = re.sub(r'<[^>]+>', '', text)
            await msg.answer_photo(photo, caption=clean, reply_markup=reply_markup)
        except Exception:
            pass


async def safe_send_message(bot, chat_id, text: str, reply_markup=None, **kwargs):
    """send_message() с поддержкой любого форматирования."""
    try:
        if _needs_entities(text):
            clean, ents = parse_html_to_entities(text)
            await bot.send_message(chat_id, clean, entities=ents or None,
                                   reply_markup=reply_markup, **kwargs)
        else:
            await bot.send_message(chat_id, text, parse_mode="HTML",
                                   reply_markup=reply_markup, **kwargs)
    except Exception:
        try:
            clean = re.sub(r'<[^>]+>', '', text)
            await bot.send_message(chat_id, clean, reply_markup=reply_markup)
        except Exception:
            pass


def extract_text_with_emoji(message: Message) -> str:
    """Извлекает текст с форматированием из сообщения Telegram в HTML."""
    text = message.text or message.caption or ""
    entities = message.entities or message.caption_entities or []
    if not entities:
        return text

    HTML_ESCAPE = {"&": "&amp;", "<": "&lt;", ">": "&gt;"}
    ENTITY_OPEN = {
        "bold":          lambda e: "<b>",
        "italic":        lambda e: "<i>",
        "underline":     lambda e: "<u>",
        "strikethrough": lambda e: "<s>",
        "code":          lambda e: "<code>",
        "pre":           lambda e: "<pre>",
        "spoiler":       lambda e: "<tg-spoiler>",
        "blockquote":    lambda e: "<blockquote>",
        "text_link":     lambda e: f'<a href="{e.url}">',
        "custom_emoji":  lambda e: f'<tg-emoji emoji-id="{e.custom_emoji_id}">',
    }
    ENTITY_CLOSE = {
        "bold": "</b>", "italic": "</i>", "underline": "</u>",
        "strikethrough": "</s>", "code": "</code>", "pre": "</pre>",
        "spoiler": "</tg-spoiler>", "blockquote": "</blockquote>",
        "text_link": "</a>", "custom_emoji": "</tg-emoji>",
    }

    from collections import defaultdict
    supported = [e for e in entities if e.type in ENTITY_OPEN]
    if not supported:
        return text

    inserts = defaultdict(list)
    for ent in supported:
        inserts[ent.offset].append((ENTITY_OPEN[ent.type](ent), True, ent.length))
        inserts[ent.offset + ent.length].append((ENTITY_CLOSE[ent.type], False, ent.length))

    result = ""
    for i, char in enumerate(text):
        if i in inserts:
            tags = inserts[i]
            for tag, _, _ in sorted([t for t in tags if not t[1]], key=lambda x: x[2]):
                result += tag
            for tag, _, _ in sorted([t for t in tags if t[1]], key=lambda x: -x[2]):
                result += tag
        result += HTML_ESCAPE.get(char, char)

    if len(text) in inserts:
        for tag, _, _ in sorted([t for t in inserts[len(text)] if not t[1]], key=lambda x: x[2]):
            result += tag

    return result


class IsAdmin(Filter):
    async def __call__(self, event) -> bool:
        uid = getattr(event.from_user, "id", None)
        return uid in get_all_admin_ids()
