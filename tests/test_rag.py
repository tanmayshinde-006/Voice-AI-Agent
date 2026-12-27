"""Tests for FAQ/price list chunking, retrieval, and grounded RAG answers."""

import pytest

from app.config import get_settings
from app.services import rag


def _has_llm_backend() -> bool:
    settings = get_settings()
    return settings.llm_provider == "ollama" or bool(settings.groq_api_key)


def test_load_chunks_starts_with_heading() -> None:
    """Every chunk comes from faq.md or price_list.md and starts with its heading."""
    chunks = rag.load_chunks()
    assert len(chunks) == 11
    for doc in chunks:
        assert doc.metadata["source"] in ("faq.md", "price_list.md")
        assert doc.page_content.startswith(doc.metadata["title"])


def test_retrieve_visit_charge_hinglish() -> None:
    """Hinglish query retrieves the Visit and inspection charge chunk."""
    docs = rag.retrieve("visit charge kitna hai", k=3)
    titles = [doc.metadata["title"] for doc in docs]
    assert "Visit and inspection charge" in titles


@pytest.mark.llm
@pytest.mark.skipif(not _has_llm_backend(), reason="No LLM API key configured")
def test_rag_visit_charge_answerable() -> None:
    """Visit charge question is answered with a cited source in 'filename | title' format."""
    res = rag.answer("What is the visit charge?")
    assert res.answerable is True
    assert "299" in res.text
    assert "price_list.md | Visit and inspection charge" in res.sources


@pytest.mark.llm
@pytest.mark.skipif(not _has_llm_backend(), reason="No LLM API key configured")
def test_rag_repair_cost_unanswerable() -> None:
    """Repair cost question must not be invented from the visit charge."""
    res = rag.answer("How much will the repair cost?")
    assert res.answerable is False
    assert res.text == rag.NO_ANSWER_KNOWN
    assert res.sources == []


@pytest.mark.llm
@pytest.mark.skipif(not _has_llm_backend(), reason="No LLM API key configured")
def test_rag_delhi_branch_unanswerable() -> None:
    """Uncovered Delhi branch question returns answerable=False."""
    res = rag.answer("Do you have a branch in Delhi?")
    assert res.answerable is False
    assert res.text == rag.NO_ANSWER_KNOWN
    assert res.sources == []
