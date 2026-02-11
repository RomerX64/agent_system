from pydantic_settings import BaseSettings
from pydantic import computed_field

class Settings(BaseSettings):
    """
    Application configuration via Environment Variables.
    """
    # Database
    DATABASE_URL: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/agent_system"

    # Redis
    REDIS_URL: str = "redis://localhost:6379/0"
    REDIS_HOST: str = "localhost"
    REDIS_PORT: int = 6379
    REDIS_PASSWORD: str = ""

    # Qdrant
    QDRANT_HOST: str = "localhost"
    QDRANT_PORT: int = 6333

    # ClickHouse
    CLICKHOUSE_HOST: str = "localhost"
    CLICKHOUSE_PORT: int = 8123
    CLICKHOUSE_USER: str = "default"
    CLICKHOUSE_PASSWORD: str = ""
    CLICKHOUSE_DB: str = "agent_system_analytics"

    @computed_field
    @property
    def CLICKHOUSE_URL(self) -> str:
        """Construct ClickHouse URL from components."""
        return f"http://{self.CLICKHOUSE_HOST}:{self.CLICKHOUSE_PORT}"

    # App
    ENVIRONMENT: str = "development"
    LOG_LEVEL: str = "INFO"

    # Google Calendar (Service Account)
    GOOGLE_SERVICE_ACCOUNT_JSON: str = ""
    GOOGLE_CALENDAR_ID: str = ""

    # AI Providers (openai / gemini)
    PRIMARY_AI_PROVIDER: str = "openai"
    OPENAI_API_KEY: str = ""
    GEMINI_API_KEY: str = ""

    # Uploads / Embeddings
    UPLOAD_DIR: str = "data/uploads"

    # TTS / Audio
    TTS_MODEL: str = "tts-1"
    TTS_VOICE: str = "alloy"
    AUDIO_OUTPUT_DIR: str = "data/audio_output"

    # Auth
    ADMIN_USERNAME: str = "admin"
    ADMIN_PASSWORD_HASH: str = ""  # bcrypt hash, generate with: python -c "from passlib.hash import bcrypt; print(bcrypt.hash('your_password'))"
    JWT_SECRET_KEY: str = "change-me-in-production"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 480  # 8 hours

    class Config:
        env_file = ".env"
        extra = "ignore"

settings = Settings()
