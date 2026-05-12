import asyncio
import logging
from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage

from config import BOT_TOKEN
from database import init_db
from handlers import main, profile, ref, tasks, help_bonus, bot_connect, games, deposit, withdraw
from handlers.admin import menu as admin_menu
from handlers.admin import users as admin_users
from handlers.admin import withdrawals as admin_withdrawals
from handlers.admin import broadcast as admin_broadcast
from handlers.admin import settings as admin_settings
from handlers.admin import sections_text as admin_sections_text

logging.basicConfig(level=logging.INFO)


async def main_func():
    await init_db()

    bot = Bot(token=BOT_TOKEN)
    dp = Dispatcher(storage=MemoryStorage())

    # Обычные хэндлеры
    dp.include_router(main.router)
    dp.include_router(profile.router)
    dp.include_router(ref.router)
    dp.include_router(tasks.router)
    dp.include_router(help_bonus.router)
    dp.include_router(bot_connect.router)
    dp.include_router(games.router)
    dp.include_router(deposit.router)
    dp.include_router(withdraw.router)

    # Админ хэндлеры (подключаем до основных чтобы фильтр IsAdmin работал первым)
    dp.include_router(admin_menu.router)
    dp.include_router(admin_users.router)
    dp.include_router(admin_withdrawals.router)
    dp.include_router(admin_broadcast.router)
    dp.include_router(admin_settings.router)
    dp.include_router(admin_sections_text.router)

    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main_func())
