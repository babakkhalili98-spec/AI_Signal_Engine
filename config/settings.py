"""
=========================================================
AI SIGNAL ENGINE
Settings V3
Optimized For Tabdeal
=========================================================
"""

from pathlib import Path
from dotenv import load_dotenv
import os

# =========================================================
# Load ENV
# =========================================================

load_dotenv()

# =========================================================
# Paths
# =========================================================

BASE_DIR = Path(__file__).resolve().parent.parent

# Keep the existing Windows project-local paths unless a deployment explicitly
# supplies APP_DATA_DIR. Cloud workers then write to an isolated external root.
RUNTIME_DATA_DIR = Path(os.getenv("APP_DATA_DIR", str(BASE_DIR))).expanduser()

CONFIG_DIR = BASE_DIR / "config"
CORE_DIR = BASE_DIR / "core"
DATABASE_DIR = RUNTIME_DATA_DIR / "database"
LOG_DIR = RUNTIME_DATA_DIR / "logs"
REPORT_DIR = RUNTIME_DATA_DIR / "reports"
CACHE_DIR = RUNTIME_DATA_DIR / "cache"
BACKTEST_DIR = RUNTIME_DATA_DIR / "backtest"
MODEL_DIR = RUNTIME_DATA_DIR / "models"
TEMP_DIR = RUNTIME_DATA_DIR / "temp"
EXPORT_DIR = RUNTIME_DATA_DIR / "exports"

IMAGE_DIR = REPORT_DIR / "charts"
PDF_DIR = REPORT_DIR / "pdf"

DATABASE_BACKUP = DATABASE_DIR / "backup"
JOURNAL_PATH = REPORT_DIR / "journal"

# =========================================================
# Create Directories
# =========================================================

DIRECTORIES = [

    DATABASE_DIR,
    LOG_DIR,
    REPORT_DIR,
    CACHE_DIR,
    BACKTEST_DIR,
    MODEL_DIR,
    TEMP_DIR,
    EXPORT_DIR,
    IMAGE_DIR,
    PDF_DIR,
    DATABASE_BACKUP,
    JOURNAL_PATH,

]

for directory in DIRECTORIES:

    directory.mkdir(

        parents=True,
        exist_ok=True,

    )

# =========================================================
# Application
# =========================================================

APP_NAME = "AI Signal Engine"

ENGINE_NAME = APP_NAME

ENGINE_VERSION = "4.0"

ENGINE_AUTHOR = "Babak Khalili"

BUILD_DATE = "2026-07-26"

DEBUG = os.getenv("AI_SIGNAL_DEBUG", "false").strip().lower() in {"1", "true", "yes"}

# Live orders require an explicit opt-in.
LIVE_TRADING_ENABLED = False

TIMEZONE = "Asia/Tehran"

LANGUAGE = "fa"

ENCODING = "utf-8"

# =========================================================
# Database
# =========================================================

DATABASE_PATH = DATABASE_DIR / "ai_signal_engine.db"

DATABASE_TIMEOUT = 30

DATABASE_CACHE_SIZE = 10000

DATABASE_SYNCHRONOUS = "NORMAL"

DATABASE_FOREIGN_KEYS = True

DATABASE_AUTO_VACUUM = True

DATABASE_MAX_CONNECTIONS = 1

# =========================================================
# Logging
# =========================================================

LOG_LEVEL = "INFO"

LOG_FILE = LOG_DIR / "ai_signal_engine.log"

ERROR_LOG = LOG_DIR / "error.log"

MAX_LOG_SIZE = 20 * 1024 * 1024

LOG_BACKUP_COUNT = 10

LOG_FORMAT = (

    "%(asctime)s | "
    "%(levelname)s | "
    "%(name)s | "
    "%(message)s"

)

# =========================================================
# Exchange
# =========================================================

EXCHANGE_NAME = "TABDEAL"  # Fixed primary source; Binance and Bybit are read-only fallbacks.

MARKET_DATA_PRIMARY = "TABDEAL"
MARKET_DATA_FALLBACKS = ("BINANCE", "BYBIT")
MARKET_CAP_RANKING_ENABLED = True
SIGNAL_GENERATION_ENABLED = True
TRADE_EXECUTION_ENABLED = False
SIGNAL_JOURNAL_ENABLED = True  # Persistent signal lifecycle journal; no broker trades.
TRADE_JOURNAL_ENABLED = False

API_TIMEOUT = 20

API_RETRY = 3

API_RETRY_DELAY = 2



REQUESTS_PER_SECOND = 2





# =========================================================
# Telegram
# =========================================================

TELEGRAM_ENABLED = os.getenv("TELEGRAM_ENABLED", "false").strip().lower() in {"1", "true", "yes"}

TELEGRAM_BOT_TOKEN = os.getenv(
    "TELEGRAM_BOT_TOKEN",
    ""
)

TELEGRAM_CHAT_ID = os.getenv(
    "TELEGRAM_CHAT_ID",
    ""
)

TELEGRAM_TIMEOUT = 20

TELEGRAM_RETRY = 3

# =========================================================
# Bale
# =========================================================

BALE_ENABLED = os.getenv("BALE_ENABLED", "false").strip().lower() in {"1", "true", "yes"}

BALE_BOT_TOKEN = os.getenv(
    "BALE_BOT_TOKEN",
    ""
)

BALE_CHAT_ID = os.getenv(
    "BALE_CHAT_ID",
    ""
)

BALE_TIMEOUT = 20

BALE_RETRY = 3

# =========================================================
print("=" * 60)
print(f"{ENGINE_NAME} Settings Loaded")
print(f"Version : {ENGINE_VERSION}")
print("=" * 60)
# =========================================================
# Capital & Risk Management
# =========================================================

DEFAULT_CAPITAL = 1000.0

# Maximum margin allocation for one position (percent of account equity).
POSITION_SIZE_PERCENT = 5.0

# Position risk is determined by the actual structural stop and recorded size.
# No fixed account-equity risk percentage is configured.

DEFAULT_LEVERAGE = 8

MIN_RISK_REWARD = 1.0

MAX_OPEN_POSITIONS = 7

MAX_DAILY_TRADES = 30

ALLOW_MULTI_SYMBOL = True

USE_DYNAMIC_POSITION_SIZE = True

MOVE_SL_TO_BREAK_EVEN = True

TRAILING_STOP = True

TRAILING_STOP_DISTANCE = 0.5

# =========================================================
# Take Profit
# =========================================================

TP1_PERCENT = 0.40

TP2_PERCENT = 0.35

TP3_PERCENT = 0.25

# =========================================================
# Scanner
# =========================================================

SCAN_INTERVAL = 30



MAX_SYMBOLS_PER_SCAN = 160





SAVE_SCAN_HISTORY = True

# =========================================================
# Signal Timeframes Supported By Tabdeal API
# =========================================================

TIMEFRAMES = [

    "30m",
    "1h",
    "2h",
    "4h",
    "6h",
    "8h",
    "12h",
    "1d",

]

# =========================================================
# Synthetic TimeFrames
# (ساخته می‌شوند، از API گرفته نمی‌شوند)
# =========================================================

CUSTOM_TIMEFRAMES = {

    "3d":  ("1d", 3),

    "1w":  ("1d", 7),

    "1M":  ("1d", 30),

}

# =========================================================
# Main Analysis TimeFrames
# =========================================================

PRIMARY_TIMEFRAMES = [

    "30m",
    "1h",
    "2h",
    "4h",
    "6h",
    "8h",
    "12h",
    "1d",

]

# =========================================================
# Scanner TimeFrames
# =========================================================

SCAN_TIMEFRAMES = [

    "30m",
    "1h",
    "2h",
    "4h",
    "6h",
    "8h",
    "12h",
    "1d",

]

# =========================================================
# Candle Settings
# =========================================================

CANDLE_LIMIT = 300

MIN_REQUIRED_CANDLES = 150

MAX_REQUIRED_CANDLES = 500

# =========================================================
# Symbols
# =========================================================

DEFAULT_SYMBOLS = [

    "BTCUSDT",

    "ETHUSDT",

    "BNBUSDT",

    "SOLUSDT",

    "XRPUSDT",

    "DOGEUSDT",

    "ADAUSDT",

    "AVAXUSDT",

]

# Optional deployment override; absent in Windows/local runs.
if os.getenv("DEFAULT_SYMBOLS"):
    DEFAULT_SYMBOLS = [
        item.strip().upper()
        for item in os.getenv("DEFAULT_SYMBOLS", "").split(",")
        if item.strip()
    ]

AUTO_LOAD_SYMBOLS = True
MAX_CRYPTO_SYMBOLS = int(os.getenv("MAX_CRYPTO_SYMBOLS", "100"))

# =========================================================
# Pivot TimeFrames
# =========================================================

PIVOT_TIMEFRAMES = [

    "1h",

    "4h",

    "1d",

]

# =========================================================
# Score
# =========================================================

MIN_SIGNAL_SCORE = 70
MIN_DIRECTIONAL_CONFIRMATIONS = 2
MIN_CORE_CONFIRMATIONS = 1
MIN_SIGNAL_CONFLUENCE = 60.0

BUY_SCORE_LIMIT = 70

SELL_SCORE_LIMIT = 70

# Provisional 100-point analysis allocation; tune only after walk-forward tests.
PROVISIONAL_SCORING_WEIGHTS = {
    "MARKET_STRUCTURE": 15.0,
    "PIVOT": 10.0,
    "ICHIMOKU": 8.0,
    "RSI": 8.0,
    "HARMONIC": 10.0,
    "CLASSIC_PATTERN": 7.0,
    "FIBONACCI": 5.0,
    "ELLIOTT_WAVE": 3.0,
    "AO": 3.0,
    "MACD": 3.0,
    "VOLUME_LIQUIDITY": 10.0,
    "ADX": 4.0,
    "PULLBACK": 11.0,
    "CANDLESTICK": 3.0,
}

STRONG_SIGNAL_SCORE = 90

WEAK_SIGNAL_SCORE = 50

SIGNAL_GRADE = {

    "C": 70,

    "B": 80,

    "B+": 85,

    "A": 90,

    "A+": 95,

}
# =========================================================
# AI ENGINE
# =========================================================

AI_ENABLED = True

LEARNING_MODE = True

SAVE_MARKET_MEMORY = True

USE_MARKET_DNA = True

USE_SIGNAL_MEMORY = True

USE_PATTERN_MEMORY = True

AI_CONFIDENCE_LIMIT = 70

# =========================================================
# INDICATORS
# =========================================================

USE_MARKET_STRUCTURE = True
USE_MACD = True
USE_ADX = True
USE_ELLIOTT_WAVE = True
USE_SMART_MONEY = True
USE_CLASSIC_PATTERN = True
USE_PULLBACK = True
USE_RSI = True

USE_ICHIMOKU = True

USE_PIVOT = True

USE_AO = True

USE_CANDLE_PATTERN = True

USE_HARMONIC = True

USE_FIBONACCI = True

USE_VOLUME = True

USE_ORDERBOOK = True

USE_OPEN_INTEREST = True

USE_FUNDING_RATE = True

USE_CVD = True

# =========================================================
# RSI
# =========================================================

RSI_PERIOD = 14

RSI_OVERBOUGHT = 80

RSI_OVERSOLD = 20

# =========================================================
# ICHIMOKU
# =========================================================

ICHIMOKU_TENKAN = 9

ICHIMOKU_KIJUN = 26

ICHIMOKU_SENKOU = 52

# =========================================================
# FIBONACCI
# =========================================================

FIB_LEVELS = [

    0.236,

    0.382,

    0.500,

    0.618,

    0.786,

    0.886,

    1.000,

    1.272,

    1.382,

    1.618,

]

# =========================================================
# CHART ENGINE
# =========================================================

SAVE_CHARTS = True

CHART_WIDTH = 1600

CHART_HEIGHT = 900

CHART_DPI = 120

SHOW_INDICATORS = True

SHOW_ENTRY_EXIT = True

# =========================================================
# CACHE
# =========================================================

CACHE_ENABLED = True

CACHE_EXPIRE = 300

CACHE_MAX_ITEMS = 1000

# =========================================================
# NEWS ENGINE
# =========================================================

USE_NEWS = True

NEWS_IMPORTANCE = [

    "red",

    "orange",

]

NEWS_LOOKBACK_HOURS = 24

NEWS_UPDATE_INTERVAL = 300

# =========================================================
# MARKET MEMORY
# =========================================================

ENABLE_MARKET_MEMORY = True

MEMORY_MAX_RECORDS = 500000

SAVE_SIGNAL_HISTORY = True

SAVE_TRADE_HISTORY = True

SAVE_NEWS_HISTORY = True

# =========================================================
# RESEARCH ENGINE
# =========================================================

RESEARCH_ENABLED = True

RESEARCH_REPORT_WEEKLY = True

RESEARCH_CREATE_HYPOTHESIS = True

RESEARCH_QUEUE_SIZE = 500

RESEARCH_VALIDATE_INDICATORS = True
# =========================================================
# BACKTEST
# =========================================================

BACKTEST_ENABLED = False  # Develop the engine, but do not execute backtests automatically.

BACKTEST_INITIAL_CAPITAL = 1000

BACKTEST_COMMISSION = 0.001

BACKTEST_SLIPPAGE = 0.0005

BACKTEST_SAVE_TRADES = True

BACKTEST_SAVE_REPORT = True

BACKTEST_SHOW_EQUITY = True

# =========================================================
# PERFORMANCE
# =========================================================

ENABLE_MULTITHREADING = True

WORKER_THREADS = 2

MAX_THREADS = 2

ASYNC_QUEUE_SIZE = 200

MAX_CPU_USAGE = 75

MAX_RAM_USAGE = 85

# =========================================================
# SCHEDULER
# =========================================================

ENABLE_SCHEDULER = True

SCAN_DELAY_SECONDS = 30

REPORT_DELAY_SECONDS = 5

DATABASE_SAVE_INTERVAL = 60

# =========================================================
# SECURITY
# =========================================================

VERIFY_SSL = True

ALLOW_ENV_OVERRIDE = True

MASK_API_KEYS = True

# =========================================================
# EXPORT
# =========================================================

EXPORT_CSV = True

EXPORT_JSON = True

EXPORT_PDF = True

EXPORT_EXCEL = False

EXPORT_SIGNAL_HISTORY = True

EXPORT_BACKTEST = True

# =========================================================
# NOTIFICATION
# =========================================================

SEND_SIGNAL_TO_TELEGRAM = True

SEND_SIGNAL_TO_BALE = False

SEND_ERROR_NOTIFICATION = True

SEND_DAILY_REPORT = True

SEND_WEEKLY_REPORT = True

SEND_MONTHLY_REPORT = True

# =========================================================
# DEBUG
# =========================================================

PRINT_SIGNALS = True

PRINT_SCORES = True

PRINT_DATABASE = False

PRINT_API = False

PRINT_NEWS = False

PRINT_INDICATORS = False

PRINT_RISK = False

PRINT_TIMEFRAME = True

# =========================================================
# STARTUP
# =========================================================

print("=" * 60)
print(f"{ENGINE_NAME} Settings Loaded")
print(f"Version : {ENGINE_VERSION}")
print("=" * 60)