from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    PROJECT_NAME: str = "IALerna API"
    API_V1_STR: str = "/api/v1"
    ENVIRONMENT: str = "development"

    HOST: str = "127.0.0.1"
    PORT: int = 8000
    RELOAD: bool = True

    BACKEND_CORS_ORIGINS: list[str] = ["http://localhost:4321"]
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-3.5-flash-lite"
    # Harness: reintentos ante errores transitorios y modelo de respaldo.
    GEMINI_FALLBACK_MODEL: str = "gemini-3.5-flash"
    GEMINI_MAX_RETRIES: int = 2
    GEMINI_RETRY_BASE_SECONDS: float = 1.0
    GEMINI_TIMEOUT_SECONDS: float = 60.0

    # Registro de interacciones (OE5). Con MONGODB_URI se guarda en MongoDB
    # Atlas; sin ella, en un archivo JSONL local (desarrollo).
    INTERACTIONS_ENABLED: bool = True
    MONGODB_URI: str = ""
    MONGODB_DB: str = "ialerna"
    MONGODB_COLLECTION: str = "interactions"
    INTERACTIONS_FILE: str = "logs/interactions.jsonl"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
