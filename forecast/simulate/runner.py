# forecast/simulate/runner.py
from datetime import date
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


from config.settings import DB_CONFIG, HOTEL_LIST, MKT_LIST
from forecast.loader import DataLoader
from forecast.machine.processor import build_features
from forecast.simulate.processor import build_elasticity_features
from forecast.simulate.elasticity import DemandElasticity
from forecast.simulate.simulator import PriceSimulator

def run_simulate():
    loader = DataLoader(DB_CONFIG)

    for hotel in HOTEL_LIST:
        print(f"### Simulating {hotel} ###")

        oh, act, cap = loader.fetch_hotel_data(hotel)
        df_state = build_features(oh, act, cap, MKT_LIST)

        df_el = build_elasticity_features(df_state)
        df_el = df_el[df_el['act_room'].notnull()]

        elasticity = DemandElasticity()
        elasticity.fit(df_el)

        today = pd.Timestamp.today().date()
        df_sim = df_state[df_state['created_at'].dt.date == today]

        sim = PriceSimulator(elasticity)
        result = sim.simulate_price_change(df_sim, price_multiplier=1.05)

        print(result[['business_date','oh_adr','sim_price','sim_room','sim_rev']].head())

if __name__ == '__main__':
    run_simulate()