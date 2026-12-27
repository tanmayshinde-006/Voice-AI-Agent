# F01. Project setup and configuration
**Goal:** a runnable empty project with databases, config and a model factory.
**Covers:** LangChain model calls, code clarity, setup steps. **Depends on:** nothing. **Time:** 30 min.

## T1.1 Folders and dependencies
- Create the layout in 00-contracts.md with an `__init__.py` in every package.
- `requirements.txt` (versions checked to install together on Python 3.12):
```
langgraph==1.3.6
langchain==1.7.1
langchain-core==1.9.6
langchain-groq==1.2.1
langchain-ollama==1.2.0
langchain-huggingface==1.3.0
sentence-transformers
langsmith==0.18.3
psycopg[binary]==3.3.11
pymongo==4.20.3
pydantic==2.14.4
pydantic-settings==2.16.4
pytest
```
- After install, pin sentence-transformers to the version pip chose.
- Add `.gitignore`: `.env`, `__pycache__/`, `.venv/`.
**Accept:** `pip install -r requirements.txt` succeeds in a fresh venv.

## T1.2 Docker services
- `docker-compose.yml` with `postgres:16` (db `repair`, user `repair`, password `repair`, port 5432) and `mongo:7` (port 27017), each with a named volume and a healthcheck.
- README note: without Docker, use local installs and change the two URLs in `.env`.
**Accept:** `docker compose up -d` shows both healthy.

## T1.3 Settings
- `.env.example`:
```
LLM_PROVIDER=groq              # groq | ollama
GROQ_API_KEY=
GROQ_MODEL=openai/gpt-oss-120b
OLLAMA_MODEL=qwen3:8b
EMBED_MODEL=sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2
DATABASE_URL=postgresql://repair:repair@localhost:5432/repair
MONGO_URL=mongodb://localhost:27017
MONGO_DB=repair
LANGSMITH_TRACING=true
LANGSMITH_API_KEY=
LANGSMITH_PROJECT=voice-repair-agent
```
- `app/config.py`: a `pydantic-settings` class `Settings` reading `.env` (ignore extra keys), and `get_settings()` cached with `lru_cache`. Call `load_dotenv()` too, so LangSmith sees its variables.
**Accept:** `python -c "from app.config import get_settings; print(get_settings().llm_provider)"` prints `groq`.

## T1.4 Model factory
- `app/llm.py`: `get_llm()` returns `ChatGroq(model=..., temperature=0, max_retries=2, timeout=30)` or `ChatOllama(model=..., temperature=0)`.
- `structured(schema)` returns `get_llm().with_structured_output(schema, method="json_schema")`.
**Accept:** a throwaway call with a two-field schema returns a Pydantic object.

## T1.5 CLI skeleton
- `app/cli.py` using `argparse`, sub-commands: `init-db`, `seed`, `run-case N`, `run-day`, `schedule`, `human-queue`, `export-results`, `chat --visit ID`. Each prints "not implemented" for now.
**Accept:** `python -m app.cli --help` lists all of them.

## Understand before moving on
- *Why a model factory?* One line in `.env` switches cloud to local if the API is rate-limited.
- *Why temperature 0?* Extraction should be repeatable.
