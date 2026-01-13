# forecast/machine/engine.py
import pandas as pd
import numpy as np
from datetime import date, timedelta
from sklearn.ensemble import HistGradientBoostingRegressor, HistGradientBoostingClassifier
from typing import Tuple, Dict, Any

class RevenueEngine:
    def __init__(self, hotel_code: str, mkt_list: list, segments: list):
        self.hotel_code = hotel_code
        self.mkt_list = mkt_list
        self.segments = segments
        self.features = [
            'lt', 'wday', 'is_tomorrow_holiday',
            'oh_occ', 'rem_cap', 'low_inv_flag',
            'ratio_cnt_jp', 'yoy_ratio'
        ] + [f'ratio_{m.lower()}' for m in mkt_list]

    def train_and_simulate(self, df: pd.DataFrame, target_date: str = None) -> Tuple[pd.DataFrame, list]:

        if target_date:
            base_dt = pd.to_datetime(target_date)
        else:
            base_dt = pd.to_datetime(date.today().isoformat())

        train_set = df[df['act_room'].notnull()].copy()
        predict_set = df[df['created_at'].dt.date == base_dt.date()].copy()

        models = {}
        eval_metrics = []

        # ===== Δroom / ΔADR を作る =====
        train_set['delta_room'] = train_set['act_room'] - train_set['oh_room']
        train_set['delta_adr']  = train_set['act_adr']  - train_set['oh_adr']

        for name, l, h in self.segments:
            mask = (train_set['lt'] >= l) & (train_set['lt'] <= h)
            train_sub = train_set[mask].copy()
            if len(train_sub) < 50:
                continue

            room_model = HistGradientBoostingRegressor(max_iter=250)
            adr_model  = HistGradientBoostingRegressor(max_iter=250)

            room_model.fit(train_sub[self.features], train_sub['delta_room'])
            adr_model.fit(train_sub[self.features], train_sub['delta_adr'])

            models[name] = (room_model, adr_model)

            # ===== eval =====
            pr = room_model.predict(train_sub[self.features])
            pa = adr_model.predict(train_sub[self.features])

            denom_room = np.sum(np.abs(train_sub['delta_room']))
            wape_room = np.sum(np.abs(pr - train_sub['delta_room'])) / denom_room if denom_room > 0 else 0
            rmse_room = np.sqrt(np.mean((pr - train_sub['delta_room']) ** 2))

            mae_adr  = np.mean(np.abs(pa - train_sub['delta_adr']))
            rmse_adr = np.sqrt(np.mean((pa - train_sub['delta_adr']) ** 2))
            dir_acc  = np.mean(np.sign(pa) == np.sign(train_sub['delta_adr']))

            eval_metrics.append({
                'hotel_code': self.hotel_code,
                'segment_name': name,
                'wape_room': round(float(wape_room), 4),
                'rmse_room': round(float(rmse_room), 2),
                'mae_adr': round(float(mae_adr), 2),
                'rmse_adr': round(float(rmse_adr), 2),
                'dir_acc_adr': round(float(dir_acc), 3),
                'sample_size': len(train_sub)
            })

        # ===== 予測（Δroom / ΔADR → forecast）=====
        if not predict_set.empty:
            def apply_forecast(row):
                seg = next((n for n,l,h in self.segments if l <= row['lt'] <= h), None)
                if seg not in models:
                    return pd.Series([np.nan]*7)

                room_model, adr_model = models[seg]
                feats_df = pd.DataFrame([row[self.features]])
                d_room = room_model.predict(feats_df)[0]
                d_adr  = adr_model.predict(feats_df)[0]

                f_room = row.oh_room + d_room
                f_adr  = row.oh_adr  + d_adr
                f_rev  = round(f_room * f_adr, 0)
                
                dor = row.oh_pax / row.oh_room if row.oh_room > 0 else 1.5
                f_pax = round(f_room * dor, 1)

                return pd.Series([d_room, d_adr, f_room, f_adr, f_rev, f_pax, seg])

            predict_set[
                ['delta_room_pred','delta_adr_pred',
                 'forecast_room','forecast_adr','forecast_rev','forecast_pax',
                 'segment_name']
            ] = predict_set.apply(apply_forecast, axis=1)
        
        return predict_set, eval_metrics