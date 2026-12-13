import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

IS_PROD = os.environ.get("FLASK_ENV") == "production" or os.environ.get("RENDER", "").lower() == "true"


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY") or os.urandom(32).hex()
    MONGO_URI = os.environ.get("MONGO_URI", "mongodb://127.0.0.1:27017/campanio")
    MONGO_DB_NAME = os.environ.get("MONGO_DB_NAME", "")
    APP_ORIGIN = os.environ.get("APP_ORIGIN", "http://localhost:5173,http://127.0.0.1:5173")
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = os.environ.get("SESSION_COOKIE_SAMESITE", "None" if IS_PROD else "Lax")
    SESSION_COOKIE_SECURE = os.environ.get("SESSION_COOKIE_SECURE", "true" if IS_PROD else "false").lower() == "true"
    PERMANENT_SESSION_LIFETIME = 600  # 10 minutes idle timeout
    ADMIN_USERNAME = os.environ.get("ADMIN_USERNAME", "Mcet@official").strip().lower()
    ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "Companio@mcet")
    TESTING = False
