# forecast/simulate/runner.py
import pandas as pd
import os
from datetime import datetime, timedelta
from config.settings import DB_CONFIG, HOTEL_LIST, MKT_LIST
from forecast.loader import DataLoader
from forecast.machine.processor import build_features
from forecast.simulate.processor import build_elasticity_features
from forecast.simulate.elasticity import DemandElasticity
from forecast.simulate.simulator import PriceSimulator

OUT_DIR = "storage/out"
os.makedirs(OUT_DIR, exist_ok=True)

# リードタイム固定
LEAD_TIMES = [120, 75, 55, 30, 14, 7, 1]

# シミュレーション期間
SIM_MONTHS_AHEAD = 5

# 価格倍率範囲
PRICE_MIN = 0.85
PRICE_MAX = 1.15

def run_simulate():
    loader = DataLoader(DB_CONFIG)

    for hotel in HOTEL_LIST:
        print(f"### Simulating {hotel} ###")

        # データロード
        oh, act, cap = loader.fetch_hotel_data(hotel)
        df_state = build_features(oh, act, cap, MKT_LIST)
        if df_state.empty:
            print("No data for hotel:", hotel)
            continue

        # 過去スナップショットで弾力性推定
        dfs_snapshot = []
        today = pd.Timestamp.today().normalize()
        for lt in LEAD_TIMES:
            snapshot = df_state[df_state['business_date'] - pd.to_timedelta(lt, unit='d') == df_state['created_at']]
            if not snapshot.empty:
                dfs_snapshot.append(snapshot)

        if not dfs_snapshot:
            print("No snapshot data for hotel:", hotel)
            continue

        df_snapshot_all = pd.concat(dfs_snapshot)
        elasticity = DemandElasticity(n_clusters=3)
        feature_importances = elasticity.fit(df_snapshot_all)
        print("Feature Importance:")
        for cluster, imp in feature_importances.items():
            print(f" Cluster {cluster}:", imp.to_dict())

        # シミュレーション対象
        last_date = today + pd.offsets.MonthEnd(SIM_MONTHS_AHEAD)
        df_sim = df_state[df_state['business_date'] <= last_date]

        sim = PriceSimulator(elasticity)
        result = sim.simulate_price_change(df_sim, price_multiplier_range=(PRICE_MIN, PRICE_MAX))

        if not result.empty:
            result.insert(0, 'hotel_code', hotel)
            out_cols = ['hotel_code','business_date','created_at','oh_adr','oh_rev','sim_price','sim_rev','multiplier']
            result_out = result[out_cols]

            # CSV出力
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            out_path = os.path.join(OUT_DIR, f"simulation_{hotel}_{ts}.csv")
            result_out.to_csv(out_path, index=False)
            print(f"Saved simulation results to {out_path}")
            print(result_out.head(5))
        else:
            print("No simulation results for hotel:", hotel)

if __name__ == "__main__":
    run_simulate()
