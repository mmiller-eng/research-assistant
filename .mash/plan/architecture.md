# Architecture

## Stack

- **Language**: Python 3.11 (pinned in `agent/.python-version`)
- **Runtime**: CPython
- **Package manager**: pip / `requirements.txt` (existing `client/requirements.txt`)
- **Test framework**: pytest (new addition to `client/`)
- **Async**: `asyncio` via `pytest-asyncio` for async test functions

## Project Structure

```
client/
  research_client.py      — existing CLI driver (unchanged)
  evaluate_report.py      — LLM-as-judge evaluator (to be modified)
  requirements.txt        — shared deps for client + tests
  tests/
    conftest.py           — shared fixtures (client, base URL, env)
    test_workflow.py      — API integration tests against LangGraph
agent/                    — LangGraph graph (read-only, not modified)
.github/workflows/
  backend-pipeline.yaml   — CI pipeline (evaluate step gets --min-score and multi-judge)
.mash/                    — MASH planning files
```

## API Test Design

- Tests call the real LangGraph API via `langgraph-sdk` (same SDK used by `research_client.py`)
- Base URL from `LANGGRAPH_API_URL` env var, defaulting to `http://localhost:8123`
- Each test creates a fresh thread (`client.threads.create()`) and tears it down after
- Tests are marked `@pytest.mark.integration` — runnable locally and in CI, always against real LLM
- Graph name: `research_assistant` (from `GRAPH_NAME` constant in research_client.py)

### Test cases
1. Thread creation — assert `thread_id` returned
2. Interrupt with analysts — assert `__interrupt__` event received, analysts list non-empty, each has `name`/`role`/`affiliation`
3. Analyst count — assert `len(analysts) == max_analysts` for a given input
4. HITL loop — send non-yes feedback, assert new interrupt received with regenerated analysts
5. Report structure — accept analysts, stream to completion, assert final report contains `# ` heading, `## Introduction`, at least one `##` body section, `## Conclusion`

## Evaluator Changes

- `evaluate_report.py` — add `--min-dimension-score N` flag: fail if any individual dimension scores below N
- `evaluate_report.py` — add `--runs N` flag: run the judge N times (default 1), compute mean per dimension, require consensus (std dev threshold)
- CI step update: add `--min-score 20 --runs 3` to the evaluate step in `backend-pipeline.yaml`
- Keep `gpt-4o-mini` as the default judge model (cost-effective); the user can override via `--model`

## Conventions

- Match the style of `research_client.py` and `evaluate_report.py`: async/await, argparse for CLIs, pydantic models for structured output
- Tests mirror behavior of the research_client.py flows, not internal implementation
- Each test is independent — no shared state between tests (fresh thread per test)
- Env vars for secrets: `OPENAI_API_KEY`, `LANGGRAPH_API_URL`
- `asyncio_mode = "auto"` is configured in `client/pytest.ini` (not in `conftest.py`); pytest configuration and fixture definitions are kept in separate files

## Dependencies

Runtime (additions to `client/requirements.txt`):
- `pytest` — test runner
- `pytest-asyncio` — async test support

No new runtime dependencies needed (langgraph-sdk, langchain-openai, pydantic already present).
