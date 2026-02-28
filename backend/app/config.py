"""Application configuration loaded from environment variables."""

from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    """Application settings from .env file."""

    # Database
    DATABASE_URL: str = "postgresql+asyncpg://user:pass@localhost/bridgeos"

    # Redis
    REDIS_URL: str = "redis://localhost:6379"

    # JWT
    JWT_SECRET: str = "bridgeos_jwt_secret_hackathon_2024"
    JWT_EXPIRE_HOURS: int = 72

    # Anthropic AI
    ANTHROPIC_API_KEY: str = ""

    # OpenRouter (fallback when Anthropic is unavailable)
    OPENROUTER_API_KEY: str = ""

    # Hardware keys
    HARDWARE_KEY_RPI: str = "bridgeos_rpi_key_2024"
    HARDWARE_KEY_ESP32_1: str = "bridgeos_esp32_nfc_key_2024"
    HARDWARE_KEY_ESP32_2: str = "bridgeos_esp32_mesh_key_2024"

    # Frontend
    FRONTEND_URL: str = "http://localhost:3000"
    PORT: int = 8000

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


settings = Settings()
