# config/settings.py
import os
from dotenv import load_dotenv
from pathlib import Path
import numpy as np

load_dotenv()

def get_env_or_raise(key: str) -> str:
    """環境変数を取得し、未設定なら例外を投げる"""
    value = os.getenv(key)
    if value is None:
        raise KeyError(f"環境変数 '{key}' が設定されていません。.env ファイルを確認してください。")
    return value

DB_HOST = get_env_or_raise("DB_HOST")
DB_USER = get_env_or_raise("DB_USER")
DB_PASS = get_env_or_raise("DB_PASS")
DB_NAME = get_env_or_raise("DB_NAME")
SHARED_DIR = get_env_or_raise("SHARED_DIR")
KEY_DIR = get_env_or_raise("KEY_DIR")

DB_PORT = int(os.getenv("DB_PORT", 3306))
BATCH_LOG_PATH = Path(os.getenv("BATCH_LOG_PATH", "logs/batch.log")).resolve()
FORECAST_LOG_PATH = Path(os.getenv("BATCH_LOG_PATH", "logs/forecast.log")).resolve()

DB_CONFIG = {
    "host": DB_HOST,
    "port": DB_PORT,
    "user": DB_USER,
    "password": DB_PASS,
    "database": DB_NAME
}

HOTEL_LIST = ['krf', 'aqa']
STR_YEARS = ["ty", "ny"]
MKT_LIST = ["AGT", "INT", "INF", "GRP", "MIC", "INB"]
SEGMENTS = [
    ('LastMinute', 0, 3), 
    ('Short', 4, 10), 
    ('Mid_S', 11, 30), 
    ('Mid_L', 31, 60), 
    ('Long', 61, 185)
]
SIM_RANGE = np.arange(-0.10, 0.11, 0.05)