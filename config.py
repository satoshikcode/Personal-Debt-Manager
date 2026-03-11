import os
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite+aiosqlite:///./data/debtkeeper.db")

UNDO_TIMEOUT_SECONDS = int(os.getenv("UNDO_TIMEOUT_SECONDS", "10"))
HISTORY_PAGE_SIZE = int(os.getenv("HISTORY_PAGE_SIZE", "20"))
TOP_DEBTORS_COUNT = int(os.getenv("TOP_DEBTORS_COUNT", "5"))

allowed_ids_str = os.getenv("ALLOWED_USER_IDS", "")
ALLOWED_USER_IDS = [int(uid.strip()) for uid in allowed_ids_str.split(",") if uid.strip().isdigit()]

if not BOT_TOKEN:
    raise ValueError("BOT_TOKEN не найден в .env файле")
