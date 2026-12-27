"""RAG service over data/faq.md and data/price_list.md with grounded answers."""

import re
from pathlib import Path

from langchain_core.documents import Document
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.vectorstores import InMemoryVectorStore
from langchain_huggingface import HuggingFaceEmbeddings
from langsmith import traceable
from pydantic import BaseModel, Field

from app.config import get_settings
from app.llm import structured

DATA_DIR = Path(__file__).resolve().parents[2] / "data"
KNOWLEDGE_FILES: tuple[str, ...] = ("faq.md", "price_list.md")
NO_ANSWER_KNOWN = (
    "I do not have that information. I have passed your question to our team."
)

_SYSTEM_PROMPT = (
    "Answer using ONLY the context. If the context does not directly answer "
    "the question, set answerable=false. A visit or inspection charge is NOT "
    "the cost of a repair. Never estimate or calculate a repair price. "
    "Reply in the customer's language, at most 2 sentences. "
    "Put every cited source in sources using the exact 'filename | title' format shown in the context."
)

_store: InMemoryVectorStore | None = None


class RagAnswer(BaseModel):
    """Structured result returned by rag.answer()."""

    answerable: bool
    text: str = ""
    sources: list[str] = Field(default_factory=list)


def load_chunks() -> list[Document]:
    """Load FAQ and price list markdown files and split them on '## ' headings."""
    chunks: list[Document] = []
    for filename in KNOWLEDGE_FILES:
        text = (DATA_DIR / filename).read_text(encoding="utf-8")
        parts = re.split(r"(?m)^## ", text)
        for section in parts[1:]:
            lines = section.strip().splitlines()
            if not lines:
                continue
            heading = lines[0].strip()
            body = "\n".join(lines[1:]).strip()
            content = f"{heading}\n{body}".strip()
            chunks.append(
                Document(
                    page_content=content,
                    metadata={"source": filename, "title": heading},
                )
            )
    return chunks


def _get_store() -> InMemoryVectorStore:
    """Lazily build and cache the in-memory vector store once per process."""
    global _store
    if _store is None:
        embeddings = HuggingFaceEmbeddings(model_name=get_settings().embed_model)
        _store = InMemoryVectorStore.from_documents(load_chunks(), embeddings)
    return _store


def retrieve(question: str, k: int = 3) -> list[Document]:
    """Return the top-k most similar FAQ/price list chunks for question."""
    return _get_store().similarity_search(question, k=k)


def _normalize_sources(raw_sources: list[str], docs: list[Document]) -> list[str]:
    """Map model-returned citations onto canonical 'filename | title' labels."""
    by_exact: dict[str, str] = {}
    by_title: dict[str, str] = {}
    by_file: dict[str, list[str]] = {}
    for doc in docs:
        source = doc.metadata["source"]
        title = doc.metadata["title"]
        label = f"{source} | {title}"
        by_exact[label.lower()] = label
        by_title[title.lower()] = label
        by_file.setdefault(source.lower(), []).append(label)

    normalized: list[str] = []
    for item in raw_sources:
        key = item.strip().lower()
        if key in by_exact:
            match = by_exact[key]
        elif key in by_title:
            match = by_title[key]
        elif key in by_file and len(by_file[key]) == 1:
            match = by_file[key][0]
        else:
            continue
        if match not in normalized:
            normalized.append(match)
    return normalized


@traceable(name="rag.answer")
def answer(question: str) -> RagAnswer:
    """Answer a customer question strictly from retrieved FAQ/price list context."""
    try:
        docs = retrieve(question, k=3)
        context = "\n\n".join(
            f"[{doc.metadata['source']} | {doc.metadata['title']}]\n"
            f"{doc.page_content}"
            for doc in docs
        )
        messages = [
            SystemMessage(content=_SYSTEM_PROMPT),
            HumanMessage(content=f"Context:\n{context}\n\nQuestion: {question}"),
        ]
        result = structured(RagAnswer).invoke(messages)
    except Exception:
        return RagAnswer(answerable=False, text=NO_ANSWER_KNOWN, sources=[])

    if not result.answerable:
        return RagAnswer(answerable=False, text=NO_ANSWER_KNOWN, sources=[])
    sources = _normalize_sources(result.sources, docs)
    return RagAnswer(answerable=True, text=result.text, sources=sources)
