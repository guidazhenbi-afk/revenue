import pandas as pd
import numpy as np
from datetime import date
from sklearn.ensemble import HistGradientBoostingRegressor, HistGradientBoostingClassifier
from sklearn.metrics import mean_squared_error
from scipy.optimize import minimize_scalar

class RevenueEngine:
    def __init__(self, mkt_list, segments):
        self.mkt_list = mkt_list
        self.segments = segments
        self.features = ['lt', 'wday', 'is_holiday', 'is_tomorrow_holiday', 'is_weekend', 'oh_occ', 'oh_adr', 'rem_cap', 'low_inv_flag', 'ratio_cnt_jp', 'pickup_7d_total'] + \
                        [f'ratio_{m.lower()}' for m in mkt_list] + [f'inter_lt_{m.lower()}' for m in mkt_list]

    def train_and_simulate(self, df):
        today_dt = pd.to_datetime(date.today().isoformat())
        train_set = df[df['act_room'].notnull()].copy()
        predict_set = df[df['created_at'].dt.date == today_dt.date()].copy()
        
        models = {'pickup_binary': {}, 'pickup_amount': {}, 'target_adr': {}}
        eval_metrics = {}

        for name, l, h in self.segments:
            mask = (train_set['lt'] >= l) & (train_set['lt'] <= h)
            train_sub = train_set[mask].copy()
            if len(train_sub) < 50: continue
            
            train_sub['has_pickup'] = (train_sub['target_pickup_ratio'] > 0.01).astype(int)
            
            models['pickup_binary'][name] = HistGradientBoostingClassifier(max_iter=250).fit(train_sub[self.features], train_sub['has_pickup'])
            models['pickup_amount'][name] = HistGradientBoostingRegressor(loss='poisson', max_iter=250).fit(
                train_sub[train_sub['has_pickup']==1][self.features], train_sub[train_sub['has_pickup']==1]['target_pickup_ratio'])
            models['target_adr'][name] = HistGradientBoostingRegressor().fit(train_sub[self.features], train_sub['target_adr'])

            preds = models['pickup_binary'][name].predict_proba(train_sub[self.features])[:, 1] * models['pickup_amount'][name].predict(train_sub[self.features])
            actuals = train_sub['target_pickup_ratio']
            
            wape = np.sum(np.abs(actuals - preds)) / np.sum(actuals) if np.sum(actuals) > 0 else 0
            rmse = np.sqrt(mean_squared_error(actuals, preds))
            eval_metrics[name] = {'wape': wape, 'rmse': rmse, 'samples': len(train_sub)}

        if not predict_set.empty:
            predict_set[['max_potential_rev', 'rec_action', 'reasoning']] = predict_set.apply(
                lambda x: pd.Series(self._run_sim(x, models)), axis=1)
            
        return predict_set, eval_metrics

    def _run_sim(self, row, models):
        lt_val = row['lt']
        seg = 'Long'
        for name, s, e in self.segments:
            if s <= lt_val <= e:
                seg = name
                break
        
        if seg not in models['pickup_binary']: 
            return row['oh_rev'], "0%", f"{seg}_Skip"
        
        # 目的関数: 収益のマイナス（minimize用）
        def objective(diff):
            sim_df = pd.DataFrame([row])
            sim_df['oh_adr'] = row['oh_adr'] * (1 + diff)
            
            # 価格変更に伴う pickup 確率と量の推論
            prob = models['pickup_binary'][seg].predict_proba(sim_df[self.features])[0][1]
            amount = models['pickup_amount'][seg].predict(sim_df[self.features])[0]
            p_pickup = prob * amount
            
            # 推定される着地ADR
            p_adr = models['target_adr'][seg].predict(sim_df[self.features])[0]
            
            # 推定収益 = min(既存予約 + 残室 × 予測ピックアップ率, キャパ) × 推定ADR
            s_room = min(row['oh_room'] + (row['rem_cap'] * p_pickup), row['capacity'])
            s_rev = s_room * p_adr
            return -s_rev

        # -20%から+50%の範囲で最適値を探索
        res = minimize_scalar(objective, bounds=(-0.20, 0.50), method='bounded')
        
        best_diff = res.x
        best_rev = -res.fun
        
        return round(best_rev, 0), f"{best_diff*100:+.1f}%", f"{seg}_Opt"