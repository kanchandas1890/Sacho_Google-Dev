import os
from pathlib import Path
from dotenv import load_dotenv

# Load .env file from backend directory or parents
env_path = Path(__file__).resolve().parent.parent / ".env"
load_dotenv(dotenv_path=env_path)


class Settings:
    DB_PATH: str = os.getenv("DB_PATH", "./sacho.db")
    CORS_ORIGIN: str = os.getenv("CORS_ORIGIN", "http://localhost:5173")
    NVIDIA_API_KEY: str = os.getenv("NVIDIA_API_KEY", "")
    NVIDIA_BASE_URL: str = os.getenv(
        "NVIDIA_BASE_URL", "https://integrate.api.nvidia.com/v1"
    )
    NVIDIA_MODEL: str = os.getenv("NVIDIA_MODEL", "")
    NVIDIA_VISION_MODEL: str = os.getenv("NVIDIA_VISION_MODEL", "")
    TAVILY_API_KEY: str = os.getenv("TAVILY_API_KEY", "")


settings = Settings()
