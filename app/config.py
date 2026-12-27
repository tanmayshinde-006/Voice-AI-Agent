"""Application settings loaded from environment variables and .env."""

from functools import lru_cache
from typing import Literal

from dotenv import load_dotenv
from pydantic_settings import BaseSettings, SettingsConfigDict

# Load .env into os.environ so LangSmith and other SDKs see their variables.
load_dotenv()


class Settings(BaseSettings):
    """Typed configuration for the voice repair agent."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    llm_provider: Literal["groq", "ollama"] = "groq"
    groq_api_key: str = ""
    groq_model: str = "openai/gpt-oss-120b"
    ollama_model: str = "qwen3:8b"
    embed_model: str = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
    database_url: str = "postgresql://repair:repair@localhost:5432/repair"
    mongo_url: str = "mongodb://localhost:27017"
    mongo_db: str = "repair"
    langsmith_tracing: bool = True
    langsmith_api_key: str = ""
    langsmith_project: str = "voice-repair-agent"


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()
