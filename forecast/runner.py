# forecast/main.py
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config.settings import DB_CONFIG, HOTEL_LIST, MKT_LIST, SEGMENTS
from config.logger import NDJsonLogger
from loader import DataLoader
from processor import build_features
from engine import RevenueEngine
from db import save_to_db

def run_forecast(logger: NDJsonLogger):
    loader = DataLoader(DB_CONFIG)
    engine = RevenueEngine(MKT_LIST, SEGMENTS)

    for hotel in HOTEL_LIST:
        print(f"### Forecasting {hotel} ###")
        oh, act, cap = loader.fetch_hotel_data(hotel)
        df = build_features(oh, act, cap, MKT_LIST)
        
        if not df.empty:
            results, metrics = engine.train_and_simulate(df)
            save_to_db(DB_CONFIG, hotel, results, metrics)
            print(f"Done {hotel}.")

if __name__ == "__main__":
    run()