# Project rules for the AI coding agent

## What this is
Voice AI repair-visit agent (AI/ML intern assignment). Text simulation of phone calls,
three agents in one LangGraph graph, RAG over a FAQ and price list, PostgreSQL + MongoDB,
LangSmith tracing. Deadline: 1 day.

## Read order
1. specs/00-contracts.md (names, types, rules: the single source of truth)
2. The one feature file you were asked to implement

## Working rules
1. Implement ONE feature file per request, task by task, in order. Do not start the next feature.
2. Never rename or change anything in 00-contracts.md. If it looks wrong, stop and say why.
3. Do not edit files under data/ or docs/ unless the task says so. data/ is the test truth.
4. Deterministic rules decide safety, do-not-call, IVR keys and scheduling. The LLM only
   understands free text and words RAG answers.
5. No secrets in code. Read them from .env through app/config.py.
6. Mock data only. No real phone calls.
7. Keep it small: plain functions, type hints, a short docstring per public function,
   files under about 200 lines. No web server, no UI, no extra frameworks.
8. If a library call fails because of a version difference, check the installed package
   (pip show, inspect.signature) instead of guessing.

## Definition of done for a feature
- All tasks ticked, the "How to test" commands run and match the expected result.
- Then reply with: files changed, how to run it, and a plain-language explanation of the
  logic (the developer must explain every part in a 20-minute review). Then STOP.
