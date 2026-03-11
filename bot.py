import asyncio
import logging
from aiogram import Bot, Dispatcher, Router, F
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.types import Message
from aiogram.filters import Command
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Callable, Dict, Any, Awaitable

import config
from database import init_db, async_session_maker, DatabaseManager
from handlers import main_router, debt_router, debtors_router, history_router, stats_router
from utils.parser import parse_smart_input
from keyboards.reply import get_main_menu_keyboard
from utils.helpers import format_amount

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

bot = Bot(
    token=config.BOT_TOKEN,
    default=DefaultBotProperties(parse_mode=ParseMode.HTML)
)
dp = Dispatcher()


from aiogram import BaseMiddleware

class AccessControlMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[Message, Dict[str, Any]], Awaitable[Any]],
        event: Message,
        data: Dict[str, Any]
    ) -> Any:
        if config.ALLOWED_USER_IDS and event.from_user.id not in config.ALLOWED_USER_IDS:
            if hasattr(event, 'answer'):
                await event.answer(
                    "🚫 <b>Доступ запрещён</b>\n\n"
                    "У тебя нет доступа к этому боту.\n\n"
                    f"Твой Telegram ID: <code>{event.from_user.id}</code>\n\n"
                    "Обратись к администратору для получения доступа.",
                    parse_mode="HTML"
                )
            return
        
        return await handler(event, data)


class DatabaseMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[Message, Dict[str, Any]], Awaitable[Any]],
        event: Message,
        data: Dict[str, Any]
    ) -> Any:
        async with async_session_maker() as session:
            data['session'] = session
            return await handler(event, data)


async def smart_input_handler(message: Message, session: AsyncSession):
    if message.text.startswith('/'):
        return
    
    if message.text in ["💸 Новый долг", "📋 Мои должники", "📊 Баланс", "📜 История"]:
        return
    
    parsed = parse_smart_input(message.text)
    
    if not parsed:
        return
    
    name, amount, currency, comment = parsed
    
    db = DatabaseManager(session)
    
    debtor = await db.get_or_create_debtor(
        telegram_user_id=message.from_user.id,
        name=name,
        currency=currency
    )
    
    transaction = await db.add_transaction(
        telegram_user_id=message.from_user.id,
        debtor_id=debtor.id,
        amount=amount,
        currency=currency,
        comment=comment if comment else None,
        can_undo=True
    )
    
    from keyboards.inline import get_undo_keyboard
    
    success_text = (
        f"✅ <b>Понял. Записал!</b>\n\n"
        f"👤 {name}\n"
        f"💰 {format_amount(amount, currency)}\n"
    )
    
    if comment:
        success_text += f"📝 {comment}\n"
    
    success_text += f"\nТекущий долг: <b>{format_amount(debtor.total_debt, debtor.currency)}</b>"
    
    await message.answer(
        success_text,
        reply_markup=get_undo_keyboard(transaction.id)
    )


dp.include_router(main_router)
dp.include_router(debt_router)
dp.include_router(debtors_router)
dp.include_router(history_router)
dp.include_router(stats_router)

fallback_router = Router()

@fallback_router.message()
async def handle_text(message: Message, session: AsyncSession):
    await smart_input_handler(message, session)

dp.include_router(fallback_router)

dp.message.middleware(AccessControlMiddleware())
dp.callback_query.middleware(AccessControlMiddleware())
dp.message.middleware(DatabaseMiddleware())
dp.callback_query.middleware(DatabaseMiddleware())


async def on_startup():
    logger.info("Инициализация базы данных...")
    await init_db()
    logger.info("База данных готова!")
    logger.info("Бот запущен!")


async def on_shutdown():
    logger.info("Бот остановлен")


async def main():
    dp.startup.register(on_startup)
    dp.shutdown.register(on_shutdown)
    
    await dp.start_polling(bot)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Бот остановлен пользователем")
