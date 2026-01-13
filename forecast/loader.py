# forecast/loader.py
import pandas as pd
import numpy as np
import mysql.connector
from datetime import date
import warnings

class DataLoader:
    def __init__(self, db_config):
        self.db_config = db_config

    def fetch_hotel_data(self, hotel_code, as_of_date=None):
        """
        as_of_date: Noneなら本日時点での予測。backtest時に指定
        """
        target_date = as_of_date if as_of_date else date.today().isoformat()
        max_date = (pd.to_datetime(target_date) + pd.offsets.MonthEnd(6)).strftime('%Y-%m-%d')
        
        conn = mysql.connector.connect(**self.db_config)

        with warnings.catch_warnings():
            warnings.filterwarnings("ignore", category=UserWarning, message=".*pandas only supports SQLAlchemy.*")

            # Onhand
            oh_query = f"""
                SELECT business_date, created_at, category_code, channel_code, room, revenue, pax 
                FROM onhand 
                WHERE hotel_code='{hotel_code}' 
                AND category_code IN ('MKT', 'CNT')
                AND DATE(created_at) <= '{target_date}'
                AND business_date BETWEEN DATE_SUB('{target_date}', INTERVAL 750 DAY) AND '{max_date}'
            """
            oh = pd.read_sql(oh_query, conn)
            
            # Actual
            act_query = f"""
                SELECT business_date, 
                       SUM(room) as act_room, 
                       SUM(revenue) as act_revenue, 
                       SUM(pax) as act_pax  
                FROM actual 
                WHERE hotel_code='{hotel_code}' 
                AND category_code = 'MKT' 
                GROUP BY business_date
            """

            act = pd.read_sql(act_query, conn)
            
            # Capacity
            cap_query = f"""
                SELECT business_date, capacity, revenue as budget_rev 
                FROM daily_budget 
                WHERE hotel_code='{hotel_code}'
                AND hotel_code='{hotel_code}'
            """
            cap = pd.read_sql(cap_query, conn)

        conn.close()

        # ADR追加
        oh['oh_adr'] = np.where(
            oh['room'] > 0,
            oh['revenue'] / oh['room'],
            np.nan
        )

        act['act_adr'] = np.where(
            act['act_room'] > 0,
            act['act_revenue'] / act['act_room'],
            np.nan
        )
        
        return oh, act, cap