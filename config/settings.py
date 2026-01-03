# core/settings.py
import os
from dotenv import load_dotenv
from pathlib import Path

load_dotenv()

DB_CONFIG = {
    "host": os.getenv("DB_HOST"),
    "port": int(os.getenv("DB_PORT", 3306)),
    "user": os.getenv("DB_USER"),
    "password": os.getenv("DB_PASS"),
    "database": os.getenv("DB_NAME")
}

SHARED_DIR = os.getenv("SHARED_DIR")
KEY_DIR = os.getenv("KEY_DIR")
LOG_PATH = Path(os.getenv("LOG_PATH", "logs/batch.log")).resolve()