# forecast/machine.backtest.py
import pandas as pd
import numpy as np
from datetime import date, timedelta
import sys
import os

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config.settings import DB_CONFIG, HOTEL_LIST, MKT_LIST, SEGMENTS
from forecast.loader import DataLoader
from forecast.machine.processor import build_features
from forecast.machine.engine import RevenueEngine

def run_backtest(target_as_of: str):
    loader = DataLoader(DB_CONFIG)
    hotel_results = []
    
    for hotel in HOTEL_LIST:
        print(f"--- Backtesting {hotel} as of {target_as_of} ---")
        engine = RevenueEngine(hotel, MKT_LIST, SEGMENTS)
        oh, act, cap = loader.fetch_hotel_data(hotel_code=hotel, as_of_date=target_as_of)
        df = build_features(oh, act, cap, MKT_LIST)

        if df.empty: continue
        
        results, _ = engine.train_and_simulate(df, target_as_of)
        if results.empty: continue

        results['business_date'] = pd.to_datetime(results['business_date']).dt.strftime('%Y-%m-%d')
        act_sub = act[['business_date', 'act_room', 'act_adr', 'act_revenue']].copy()
        act_sub['business_date'] = pd.to_datetime(act_sub['business_date']).dt.strftime('%Y-%m-%d')
        
        cols_to_drop = [c for c in ['act_room', 'act_adr', 'act_revenue'] if c in results.columns]
        if cols_to_drop:
            results = results.drop(columns=cols_to_drop)
        
        compare_df = results.merge(act_sub, on='business_date', how='inner')
        compare_df['hotel_code'] = hotel
        compare_df['room_diff'] = compare_df['forecast_room'] - compare_df['act_room']
        compare_df['adr_diff'] = compare_df['forecast_adr'] - compare_df['act_adr']
        compare_df['rev_diff'] = compare_df['forecast_rev'] - compare_df['act_revenue']
        compare_df['rev_error_pct'] = (compare_df['forecast_rev'] / compare_df['act_revenue'] - 1).fillna(0)
        
        cols = [
            'hotel_code', 'business_date', 'lt', 
            'forecast_room', 'act_room', 'room_diff',
            'forecast_adr', 'act_adr', 'adr_diff',
            'forecast_rev', 'act_revenue', 'rev_diff', 'rev_error_pct'
        ]
        hotel_results.append(compare_df[cols])

    if not hotel_results:
        return pd.DataFrame()
    
    result = pd.concat(hotel_results, ignore_index=True)
    result.to_csv(f"storage/out/backtest.csv")
    return pd.concat(hotel_results, ignore_index=True)

def run_batch_evaluation(target_dates):
    """
    指定期間の各日を基準日としてバックテストを実行し、LTごとの精度を算出する
    """
    
    all_results = []

    for current_as_of in target_dates:
        print(f"=== Starting Batch Backtest {current_as_of} ===")
        as_of_str = current_as_of.strftime('%Y-%m-%d')
        daily_df = run_backtest(as_of_str) 
        if daily_df is not None and not daily_df.empty:
            all_results.append(daily_df)

    if not all_results:
        print("No data collected.")
        return

    full_df = pd.concat(all_results, ignore_index=True)
    full_df['lt_group'] = (full_df['lt'] // 7) * 7
    full_df['abs_error_pct'] = (full_df['forecast_rev'] / full_df['act_revenue'] - 1).abs()

    summary = full_df.groupby(['hotel_code','lt_group']).agg(
        count=('business_date', 'count'),
        avg_rev_error=('abs_error_pct', 'mean'),
        rmse_room=('room_diff', lambda x: np.sqrt(np.mean(x**2))),
        mae_adr=('adr_diff', lambda x: np.mean(np.abs(x)))
    ).reset_index()

    print("\n=== Accuracy Summary by Lead Time (MAPE) ===")
    summary['avg_rev_error'] = (summary['avg_rev_error'] * 100).round(2).apply(lambda x: f"{x}%")
    print(summary)

    # まとめて保存
    summary.to_csv("storage/out/batch_evaluation_summary.csv", index=False)
    print("\nSummary saved to storage/out/batch_evaluation_summary.csv")

if __name__ == "__main__":
    targets = [pd.to_datetime(d) for d in ['2025-09-01']]
    run_batch_evaluation(target_dates=targets)