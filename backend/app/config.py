import os
from pathlib import Path
from dotenv import load_dotenv

# Load .env file from backend directory or parents
env_path = Path(__file__).resolve().parent.parent / ".env"
load_dotenv(dotenv_path=env_path)


class Settings:
    DB_PATH: str = os.getenv("DB_PATH", "./sacho.db")
    CORS_ORIGIN: str = os.getenv("CORS_ORIGIN", "http://localhost:5173")
    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")
    GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "")


settings = Settings()
