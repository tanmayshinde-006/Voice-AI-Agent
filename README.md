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

Only mock data is traced. Paste public LangSmith share links here after opening each trace and clicking **Share**:

- **Successful run (`case-7`):** `<paste LangSmith share link>`
- **Failed run (`case-6 --inject-fault crash`):** `<paste LangSmith share link>`
- **Graceful LLM failure (`case-7 --inject-fault llm`):** `<paste LangSmith share link>`
