# main.py
from core.runner import run_batch
from forecast.runner import run_forecast
from config.logger import NDJsonLogger
from config.settings import BATCH_LOG_PATH, FORECAST_LOG_PATH

batch_logger = NDJsonLogger(BATCH_LOG_PATH)
forecast_logger = NDJsonLogger(FORECAST_LOG_PATH)

def main():
    print(f"### MAIN EXECUTED: {__file__} ###")
    print(f"### LOGFILE: {batch_logger.path} ###")
    run_batch(batch_logger)
    run_forecast(forecast_logger)

if __name__ == "__main__":
    main()