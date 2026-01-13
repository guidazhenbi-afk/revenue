# forecast/simulate/elasticity.py
import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression

class DemandElasticity:
    def __init__(self):
        self.models = {}

    def fit(self, df):
        for (ltb, cap), g in df.groupby(['lt_bucket','is_cap_binding']):
            if len(g) < 100:
                continue

            X = g[['log_price']]
            y = g['log_pickup']

            model = LinearRegression()
            model.fit(X, y)

            self.models[(ltb, cap)] = {
                'model': model,
                'elasticity': float(model.coef_[0]),
                'n': len(g)
            }

    def predict_pickup(self, row, price_new):
        key = (row.lt_bucket, row.is_cap_binding)
        if key not in self.models:
            return 0.0

        e = self.models[key]['elasticity']
        price_old = row.oh_adr

        # ΔlogQ = ε * ΔlogP
        return row.pickup * np.exp(e * np.log(price_new / price_old))
