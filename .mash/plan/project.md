# Project

## Overview
A LangGraph-powered agentic research assistant (Python backend + React/Vite frontend) that orchestrates multiple AI analyst personas to research a topic via parallel interviews and synthesizes findings into a structured report. This MASH project focuses exclusively on improving test coverage for the backend: adding a real API test suite and hardening the LLM-as-judge evaluator so it actually gates CI deploys.

## Goals
- Add a pytest API test suite that calls the real LangGraph agent API (local dev server + staging CI), asserting: thread creation, interrupt fires with analyst objects, analyst count matches input, HITL loop (non-yes feedback regenerates analysts), and final report contains Introduction/body sections/Conclusion
- Harden the LLM-as-judge evaluator: enforce a `--min-score` threshold in the CI step so low-quality reports fail the pipeline, add multi-judge consensus (multiple evaluation passes with agreement required), and review/refine existing scoring criteria for relevance

## Non-Goals
- Changes to the Playwright frontend E2E test suite
- Provisioning or configuring a new staging/Cloud Run environment
- New user-facing product features
- Refactoring or changing the LangGraph agent graph logic itself

## Technology Preferences
- Python / pytest for API tests (consistent with existing `client/` tooling)
- LangGraph SDK (`langgraph-sdk`) for API calls in tests
- `gpt-4o-mini` judge (current) — evaluate whether to upgrade or run multiple passes

## Users
- Single developer (local) + GitHub Actions CI pipeline

## Success Criteria
- pytest API test suite passes cleanly against the local LangGraph dev server with no flakiness
- Backend CI pipeline (`backend-pipeline.yaml`) fails if the research report scores below a defined minimum threshold
- Evaluator runs multiple judge passes and requires consensus before declaring pass
- A broken graph node (e.g. wrong output shape or missing field) causes at least one API test to fail
