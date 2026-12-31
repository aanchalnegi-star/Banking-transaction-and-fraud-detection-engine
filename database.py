import pymysql
from pymysql.cursors import DictCursor
from config import Config

def get_connection():
    """Create a fresh MySQL connection. The caller is responsible for closing it."""
    return pymysql.connect(
        host=Config.DB_HOST,
        port=Config.DB_PORT,
        user=Config.DB_USER,
        password=Config.DB_PASSWORD,
        database=Config.DB_NAME,
        cursorclass=DictCursor,
        autocommit=False,
        charset="utf8mb4"
    )
