---
id: 1
title: API Integration Test Suite
---

# API Integration Test Suite

## Description
Add a pytest test suite in `client/tests/` that exercises the real LangGraph agent API end-to-end. Tests call `http://localhost:8123` (or `LANGGRAPH_API_URL`) using the `langgraph-sdk`, create real threads, stream real runs, and make behavioral assertions about the graph's output — no mocking.

## Acceptance Criteria
- `pytest client/tests/` runs without error when the LangGraph dev server is up
- Test: thread creation returns a `thread_id`
- Test: initial stream receives an `__interrupt__` event with a non-empty analysts list; each analyst has `name`, `role`, and `affiliation`
- Test: `max_analysts=2` input produces exactly 2 analysts at the interrupt
- Test: sending non-yes feedback resumes the graph and produces a new interrupt with a non-empty analysts list (regeneration occurred)
- Test: accepting analysts (`"yes"`) streams to completion and produces a `final_report` string containing `## Introduction`, at least one additional `##` section, and `## Conclusion`
- Each test creates its own thread and does not depend on other tests

## Verification Steps
1. **Run**: `cd client && LANGGRAPH_API_URL=http://localhost:8123 pytest tests/ -v`
   **Expect**: All tests pass; output shows 5 test cases collected and passing

2. **Run**: `cd client && pytest tests/test_workflow.py::test_interrupt_fires_with_analysts -v`
   **Expect**: Single test passes; stdout shows analyst names printed by the test

3. **Run** (failure case): Stop the LangGraph server, then `pytest tests/ -v`
   **Expect**: Tests fail with a connection error (not a silent pass) — confirms tests are actually hitting the API

## Regression tests
- All 5 API tests must continue to pass after evaluator changes (Feature 2) are applied
- `research_client.py` CLI must still work: `python research_client.py "test topic" --accept`

## Technical Notes
- Use `pytest-asyncio` with `asyncio_mode = "auto"` in `conftest.py` or `pytest.ini`
- Create a shared `client` fixture in `conftest.py` that reads `LANGGRAPH_API_URL` env var
- Each test should call `client.threads.delete(thread_id)` in a `finally` block to avoid thread accumulation
- Graph name constant: `"research_assistant"` (matches `GRAPH_NAME` in `research_client.py`)
- Add `pytest` and `pytest-asyncio` to `client/requirements.txt`
- Stream using `stream_mode="updates"` to match existing client behavior
