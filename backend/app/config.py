"""
DevScope — Application Configuration
Loads settings from environment variables. Supports .env files via python-dotenv.
"""

import os
from pathlib import Path

from dotenv import load_dotenv

# Load .env file from the backend root (one level up from app/)
_env_path = Path(__file__).resolve().parent.parent / ".env"
load_dotenv(_env_path)


class Settings:
    """Central configuration loaded from environment variables."""

    APP_NAME: str = "DevScope"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = os.getenv("DEVSCOPE_DEBUG", "false").lower() == "true"

    # Server
    HOST: str = os.getenv("DEVSCOPE_HOST", "127.0.0.1")
    PORT: int = int(os.getenv("DEVSCOPE_PORT", "8000"))

    # External API timeouts (seconds)
    REQUEST_TIMEOUT: int = int(os.getenv("DEVSCOPE_REQUEST_TIMEOUT", "15"))

    # CORS — comma-separated origins. No wildcard allowed.
    CORS_ORIGINS: list = [
        origin.strip()
        for origin in os.getenv(
            "DEVSCOPE_CORS_ORIGINS",
            "http://localhost:5500,http://127.0.0.1:5500",
        ).split(",")
        if origin.strip() and origin.strip() != "*"
    ]

    # Logging
    LOG_LEVEL: str = os.getenv("DEVSCOPE_LOG_LEVEL", "INFO").upper()


settings = Settings()
