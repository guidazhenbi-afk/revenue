# forecast/loader.py
import pandas as pd
import mysql.connector
from datetime import date
import warnings

class DataLoader:
    def __init__(self, db_config):
        self.db_config = db_config

    def fetch_hotel_data(self, hotel_code):
        today = date.today().isoformat()
        max_date = (pd.to_datetime(today) + pd.offsets.MonthEnd(6)).strftime('%Y-%m-%d')
        conn = mysql.connector.connect(**self.db_config)

        with warnings.catch_warnings():
            warnings.filterwarnings("ignore", category=UserWarning, message=".*pandas only supports SQLAlchemy.*")
        
        # 元のクエリを再現
        oh_query = f"""
            SELECT business_date, created_at, category_code, channel_code, room, revenue 
            FROM onhand 
            WHERE hotel_code='{hotel_code}' 
            AND business_date BETWEEN DATE_SUB('{today}', INTERVAL 750 DAY) AND '{max_date}'
        """
        oh = pd.read_sql(oh_query, conn)
        act = pd.read_sql(f"SELECT business_date, SUM(room) as act_room, SUM(revenue) as act_revenue FROM actual WHERE hotel_code='{hotel_code}' AND category_code='MKT' GROUP BY business_date", conn)
        cap = pd.read_sql(f"SELECT business_date, capacity, revenue as budget_rev FROM daily_budget WHERE hotel_code='{hotel_code}'", conn)
        
        conn.close()
        return oh, act, cap