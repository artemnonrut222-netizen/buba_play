import asyncio
from aiogram import Bot, Dispatcher, types, F

# Вставь сюда свой токен
TOKEN = "8723811032:AAHl3RdCpdUnz4Gx2AzpU6DsUNvtx8mhBuI"

bot = Bot(token=TOKEN)
dp = Dispatcher()

@dp.message()
async def get_emoji_id(message: types.Message):
    # Проверяем, есть ли в сообщении премиум-эмодзи
    # Они находятся в списке entities сообщения
    if message.entities:
        for entity in message.entities:
            if entity.type == "custom_emoji":
                emoji_id = entity.custom_emoji_id
                await message.reply(f"🆔 ID эмодзи: <code>{emoji_id}</code>", parse_mode="HTML")
                return
    
    await message.reply("Отправь мне один премиум-эмодзи, чтобы узнать его ID.")

async def main():
    print("Бот запущен и готов выдавать ID!")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())