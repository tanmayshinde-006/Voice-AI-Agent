"""Pytest configuration: disable LangSmith tracing only during test runs."""

import os

# Must run before test modules import app.config (load_dotenv keeps pre-set env vars).
os.environ["LANGSMITH_TRACING"] = "false"
os.environ["LANGCHAIN_TRACING_V2"] = "false"
