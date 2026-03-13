# forecast/simulate/simulator.py
import pandas as pd
import numpy as np
from scipy.optimize import minimize_scalar

class PriceSimulator:
    def __init__(self, elasticity):
        self.elasticity = elasticity

    def predict_pickup_batch(self, df, price_col='sim_price'):
        """
        df: DataFrame, price_col で予測
        """
        feature_names = self.elasticity.feature_names_
        X_pred = df[feature_names].copy()
        X_pred['oh_adr'] = df['oh_adr']  # oh_adr は必須

        df['cluster'] = self.elasticity.cluster_model.predict(
            df[['oh_adr']].fillna(df['oh_adr'].mean())
        )
        
        # クラスタ毎の弾力性を利用して pickup 予測
        df['sim_room'] = df.apply(
            lambda row: self.elasticity.predict_pickup(row, price_multiplier=1.0),
            axis=1
        )
        return df

    def simulate_price_change(self, df_sim, price_multiplier_range=(0.85, 1.15)):
        """
        price_multiplier_range: (min, max)
        """
        df = df_sim.copy()
        df['sim_price'] = df['oh_adr']  # 初期値

        def revenue_neg(multiplier):
            df['sim_price'] = df['oh_adr'] * multiplier
            df_pred = self.predict_pickup_batch(df, price_col='sim_price')
            df_pred['sim_rev'] = df_pred['sim_price'] * df_pred['sim_room']
            return -df_pred['sim_rev'].sum()  # 最大化問題を最小化に変換

        res = minimize_scalar(revenue_neg, bounds=price_multiplier_range, method='bounded')
        best_multiplier = res.x

        # 最終シミュレーションを適用
        df['sim_price'] = df['oh_adr'] * best_multiplier
        df = self.predict_pickup_batch(df, price_col='sim_price')
        df['sim_rev'] = df['sim_price'] * df['sim_room']
        df['multiplier'] = best_multiplier

        return df
