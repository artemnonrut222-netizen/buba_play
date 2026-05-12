# 🎮 Буба — Telegram Bot

## Установка

1. Установи зависимости:
```
pip install -r requirements.txt
```

2. Вставь токен бота в `config.py`:
```python
BOT_TOKEN = "ТВОЙ_ТОКЕН_СЮДА"
```
Токен получи у @BotFather → /newbot

3. Запусти бота:
```
python bot.py
```

## Структура файлов

```
buba_bot/
├── bot.py           — точка входа, запуск
├── config.py        — токен бота
├── database.py      — SQLite база данных
├── keyboards.py     — все клавиатуры (Reply + Inline)
├── requirements.txt — зависимости
└── handlers/
    ├── main.py      — /start и главное меню
    ├── profile.py   — профиль, пополнить, вывести, реф.система
    ├── play.py      — играть
    ├── tasks.py     — задания
    ├── help_bonus.py — помощь и бонус
    ├── bot_connect.py — подключить бота
    └── ref.py       — зарезервирован для логики рефералов
```

## База данных (buba.db)

Таблица `users`:
- user_id, username, full_name
- balance, deposited (финансы в монетах)
- games_played, max_bet, min_bet, turnover
- ref_id, ref_count, ref_earned (рефералы)
- tasks_done, created_at
