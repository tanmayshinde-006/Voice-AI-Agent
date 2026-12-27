# F05. RAG: FAQ and price list
**Goal:** answer customer questions only from our two documents; otherwise say so and hand off.
**Covers:** RAG requirement; test case 7. **Depends on:** F01. **Time:** 45 min.

## T5.1 Load and chunk
- `data/faq.md` and `data/price_list.md` are provided. Split on `## ` headings so each Q&A or price section is one chunk; keep `metadata={"source": file, "title": heading}`.
**Accept:** every chunk starts with its heading.

## T5.2 Index
- `services/rag.py`: `HuggingFaceEmbeddings(model_name=settings.embed_model)` + `InMemoryVectorStore.from_documents`. Build once, lazily.
- Retrieve top 3 with `similarity_search`. (The model downloads on first run; do it before recording the demo.)
**Accept:** "visit charge kitna hai" retrieves the visit charge chunk.

## T5.3 Grounded answer
- `class RagAnswer(BaseModel): answerable: bool; text: str = ""; sources: list[str] = []`
- Prompt: "Answer using ONLY the context. If the context does not directly answer the question, set answerable=false. A visit or inspection charge is NOT the cost of a repair. Never estimate or calculate a repair price. Reply in the customer's language, at most 2 sentences."
- `answer(question)`: structured call; if `answerable` is false, text = NO_ANSWER_KNOWN. If the model call fails, treat as not answerable.
**Accept:** "What is the visit charge?" answered with source; "How much will the repair cost?" gives answerable=false; "Do you have a branch in Delhi?" gives false.

## T5.4 Tests
- `tests/test_rag.py` for the three questions above (marked `llm`, skipped without a key).

## Understand before moving on
- *Why RAG instead of putting the FAQ in the prompt?* It is required, it scales, and it gives sources.
- *How do you stop invented prices?* Grounding instruction, `answerable` flag, and a fixed fallback sentence.
