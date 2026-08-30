"""
Centralized application configuration.

Everything here is sourced from environment variables (see .env.example at
the repo root). Nothing sensitive is hardcoded. This is the single place
that decides which LLM/embedding backends are active, so the rest of the
app never has to know whether Ollama/GitHub are actually configured.
"""
from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # --- App ---
    APP_NAME: str = "AI Employee Onboarding & Internal Knowledge Agent"
    ENV: str = "development"

    # --- Database ---
    DATABASE_URL: str = "postgresql+psycopg2://postgres:postgres@localhost:5432/nexora"

    # --- Auth ---
    JWT_SECRET: str = "change-me-in-production"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 60 * 12  # 12 hours

    # --- LLM (Ollama, free & local by default) ---
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_MODEL: str = "llama3.1:8b"
    LLM_REQUEST_TIMEOUT_SECONDS: int = 60

    # Optional paid providers. Only used if explicitly enabled — the app
    # must work with these left blank.
    OPENAI_API_KEY: str = ""
    ANTHROPIC_API_KEY: str = ""
    LLM_PROVIDER: str = "ollama"  # ollama | openai | anthropic

    # --- Embeddings (local, free) ---
    EMBEDDING_MODEL: str = "all-MiniLM-L6-v2"
    EMBEDDING_DIM: int = 384

    # --- RAG tuning ---
    CHUNK_SIZE_CHARS: int = 1200
    CHUNK_OVERLAP_CHARS: int = 150
    RETRIEVAL_TOP_K: int = 5
    RETRIEVAL_MIN_SIMILARITY: float = 0.25  # below this -> "low confidence"

    # --- GitHub (optional) ---
    GITHUB_TOKEN: str = ""
    GITHUB_OWNER: str = ""
    GITHUB_REPO: str = ""

    # --- Document staleness (Knowledge Health) ---
    STALE_DOCUMENT_DAYS: int = 180

    # --- Uploads ---
    UPLOAD_DIR: str = "./data/documents"
    MAX_UPLOAD_MB: int = 20
    ALLOWED_UPLOAD_EXTENSIONS: tuple = (".pdf", ".docx", ".txt", ".md")

    # --- CORS ---
    FRONTEND_ORIGIN: str = "http://localhost:5173"


@lru_cache
def get_settings() -> Settings:
    return Settings()
