"""LLM model factory supporting Groq and Ollama backends."""

from typing import Any, TypeVar

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.runnables import Runnable
from langchain_groq import ChatGroq
from langchain_ollama import ChatOllama
from pydantic import BaseModel

from app.config import get_settings

T = TypeVar("T", bound=BaseModel)


def get_llm() -> BaseChatModel:
    """Create the configured chat model with temperature 0 for repeatable output."""
    settings = get_settings()
    if settings.llm_provider == "groq":
        return ChatGroq(
            model=settings.groq_model,
            api_key=settings.groq_api_key or None,
            temperature=0,
            max_retries=2,
            timeout=30,
        )
    if settings.llm_provider == "ollama":
        return ChatOllama(
            model=settings.ollama_model,
            temperature=0,
        )
    raise ValueError(f"Unsupported LLM_PROVIDER: {settings.llm_provider!r}")


def structured(schema: type[T]) -> Runnable[Any, T]:
    """Return the configured chat model bound to a Pydantic JSON schema output."""
    return get_llm().with_structured_output(schema, method="json_schema")
