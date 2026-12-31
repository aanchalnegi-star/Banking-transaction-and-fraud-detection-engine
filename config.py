import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "change-this-development-secret")
    DB_HOST = os.getenv("DB_HOST", "localhost")
    DB_PORT = int(os.getenv("DB_PORT", "3306"))
    DB_USER = os.getenv("DB_USER", "root")
    DB_PASSWORD = os.getenv("DB_PASSWORD", "")
    DB_NAME = os.getenv("DB_NAME", "banking_fraud_db")
    LARGE_TRANSACTION_THRESHOLD = float(os.getenv("LARGE_TRANSACTION_THRESHOLD", "50000"))
    RAPID_WINDOW_MINUTES = int(os.getenv("RAPID_WINDOW_MINUTES", "5"))
    RAPID_TRANSACTION_COUNT = int(os.getenv("RAPID_TRANSACTION_COUNT", "3"))
