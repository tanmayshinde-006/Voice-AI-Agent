# Voice Repair Agent

Text simulation of phone calls for appliance repair-visit scheduling, using LangGraph, LangChain, RAG over a FAQ and price list, PostgreSQL, MongoDB, and LangSmith tracing.

## Setup (F01)

### 1. Create a virtual environment and install dependencies

```powershell
py -3.14 -m venv --system-site-packages .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

> Note: Python 3.12+ is required for the pinned package versions (on this machine, Python 3.10 is the default `python`, while `py -3.14` provides Python 3.14.2). Use `py -3.14 -m venv .venv` for a fully isolated environment.

### 2. Configure environment variables

Copy `.env.example` to `.env` and fill in `GROQ_API_KEY` (and optionally `LANGSMITH_API_KEY`).

> Verified Groq model for `export-results` and `run-day`: **`openai/gpt-oss-20b`** (used for `docs/test-results.md` and `docs/db-demo.md`; `openai/gpt-oss-120b` also passed cases 1–8 and `run-day` earlier before hitting its 100 RPD free-tier limit).

### 3. Start databases

With Docker:

```powershell
docker compose up -d
docker compose ps
```

Without Docker: install PostgreSQL 16 and MongoDB 7 locally, create the `repair` database and user, and update `DATABASE_URL` and `MONGO_URL` in `.env`.

### 4. Quick checks

```powershell
python -c "from app.config import get_settings; print(get_settings().llm_provider)"
python -m app.cli --help
```

## Traces

Only mock data is traced.

- **Successful run (`case-7`):** https://aws.smith.langchain.com/public/7785745d-da90-441f-ae73-781cb0641a91/r/01a2b936-3bab-74e3-851e-a797add2da83?start_time=2026-12-27T20%3A34%3A28.907442Z
- **Failed run, fault injected on purpose (`case-6 --inject-fault crash`):** https://aws.smith.langchain.com/public/21895d73-4d32-47c8-805c-98afcf50b947/r/01a2b936-88b6-7154-9e83-cf8eeddace9f?start_time=2026-12-27T20%3A34%3A48.63044Z
