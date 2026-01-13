# forecast/simulate/simulator.py
import pandas as pd

class PriceSimulator:
    def __init__(self, elasticity_model):
        self.elasticity = elasticity_model

    def simulate_price_change(self, df, price_multiplier):
        df = df.copy()
        df['sim_price'] = df['oh_adr'] * price_multiplier

        df['sim_pickup'] = df.apply(
            lambda r: self.elasticity.predict_pickup(r, r.sim_price),
            axis=1
        )

        df['sim_room'] = df['oh_room'] + df['sim_pickup']
        df['sim_rev']  = df['sim_room'] * df['sim_price']

        return df
