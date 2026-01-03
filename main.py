# main.py
from core.runner import run
from core.logger import NDJsonLogger
from config.settings import LOG_PATH

logger = NDJsonLogger(LOG_PATH)

def main():
    run(logger)

if __name__ == "__main__":
    main()