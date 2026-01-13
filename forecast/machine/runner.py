# forecast/machine/runner.py
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config.settings import DB_CONFIG, HOTEL_LIST, MKT_LIST, SEGMENTS
from config.logger import NDJsonLogger
from forecast.loader import DataLoader
from forecast.machine.processor import build_features
from forecast.machine.engine import RevenueEngine
from forecast.machine.db import save_to_db

def run_forecast():
    loader = DataLoader(DB_CONFIG)
    
    for hotel in HOTEL_LIST:
        print(f"### Forecasting {hotel} ###")
        engine = RevenueEngine(hotel, MKT_LIST, SEGMENTS)
        oh, act, cap = loader.fetch_hotel_data(hotel)
        df = build_features(oh, act, cap, MKT_LIST)
        
        if not df.empty:
            results, metrics = engine.train_and_simulate(df)
            forecast, eval = save_to_db(DB_CONFIG, hotel, results, metrics)
            print(f"### Done {hotel} ###")
            print(f"### forecast: {forecast} ###")
            print(f"### eval: {eval} ###")

if __name__ == "__main__":
    run_forecast()