# F11. README, diagrams, integration design, video
**Goal:** a submission a reviewer can run and understand. **Covers:** "What to submit" (25 marks with design and docs). **Depends on:** all. **Time:** 2 h.

## T11.1 README.md
Sections in this order: overview; flow diagram (`docs/graph.mmd` in a mermaid block); setup (venv, install, docker, .env); commands; which database holds what and why; how double booking is prevented; decision rules; test results link; LangSmith trace links; JSONL samples; assumptions and limitations.
**Accept:** follow it in a fresh clone and it works.

## T11.2 Flow diagram and integration design
- `docs/flow.md` and `docs/integration-design.md` are provided. Check they match the built code, then export the design to ONE page (PDF).
**Accept:** one page, readable.

## T11.3 Demo video (3 minutes)
| Time | Show |
|---|---|
| 0:00-0:20 | Problem and flow diagram |
| 0:20-1:30 | run-case 6 (urgent interrupt), 5 (full slot), 3 (not home, waitlist fill) |
| 1:30-2:00 | run-case 7 (unknown price handed to human) |
| 2:00-2:30 | Schedule SQL, Mongo query |
| 2:30-3:00 | Two LangSmith traces, integration page |
Run the models once before recording so nothing downloads on camera. Keep `.env` closed.

## T11.4 Final check
Repo has no secrets; all 8 results; 10 JSONL lines; two working trace links; video link; you can answer every "Understand" question.
