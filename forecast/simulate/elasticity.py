# forecast/simulate/elasticity.py
import pandas as pd
import numpy as np
from sklearn.ensemble import RandomForestRegressor
from sklearn.preprocessing import StandardScaler
from sklearn.cluster import KMeans

class DemandElasticity:
    def __init__(self, n_clusters=3, random_state=42):
        self.n_clusters = n_clusters
        self.random_state = random_state
        self.cluster_model = None
        self.models = {}
        self.feature_names_ = []
        self.feature_importances_ = {}

    def fit(self, df_snapshot, feature_names=None):
        """
        df_snapshot: 過去スナップショット（created_atで回す）
        feature_names: 弾力性モデルに使う特徴量
        """
        assert not df_snapshot.empty, "df_snapshot is empty!"
        assert 'oh_adr' in df_snapshot.columns, "oh_adr is required!"
        X_cluster = df_snapshot[['oh_adr']].copy()
        X_cluster = X_cluster.fillna(X_cluster.mean())
        self.cluster_model = KMeans(n_clusters=self.n_clusters, random_state=self.random_state)
        df_snapshot['cluster'] = self.cluster_model.fit_predict(X_cluster)

        if feature_names is None:
            feature_names = [c for c in df_snapshot.columns if c not in [
                'business_date', 'created_at', 'act_room', 'act_revenue', 'target_pickup_ratio', 'target_adr', 'raw_target', 'cluster'
            ]]

        self.feature_names_ = feature_names

        # Clusterごとに学習
        for cluster_id in df_snapshot['cluster'].unique():
            df_c = df_snapshot[df_snapshot['cluster'] == cluster_id].copy()
            y = df_c['target_pickup_ratio']
            X = df_c[feature_names].fillna(0)

            model = RandomForestRegressor(n_estimators=100, random_state=self.random_state)
            model.fit(X, y)
            self.models[cluster_id] = model
            # Feature importance 保存
            self.feature_importances_[cluster_id] = pd.Series(model.feature_importances_, index=X.columns).sort_values(ascending=False)
        
        return self.feature_importances_

    def predict_pickup(self, row, price_multiplier, feature_names=None):
        """
        row: pd.Series
        price_multiplier: float
        """
        cluster = row['cluster']
        model = self.models[cluster]
        
        if feature_names is None:
            feature_names = list(self.feature_importances_[cluster].index)

        # ADR変化によるpickupのスケーリング
        baseline_adr = row['oh_adr']
        row_scaled = row.copy()
        row_scaled['oh_adr'] = baseline_adr * price_multiplier

        # DataFrameに変換して列名を保持
        X_scaled = pd.DataFrame([row_scaled[feature_names]])

        pred_ratio = model.predict(X_scaled)[0]
        return max(pred_ratio * row['rem_cap'], 0)  # 負は0にクリップ

