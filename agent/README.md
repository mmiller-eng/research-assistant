# Agent

LangGraph-powered agentic backend that orchestrates multiple AI analyst personas to research a topic via parallel interviews and synthesizes the findings into a structured report.

## Architecture

The graph is defined in `research_assistant.py` and exposes the compiled `graph` object. There are two nested `StateGraph`s:

**Outer graph** (`ResearchGraphState`) — top-level workflow:
```
create_analysts → human_feedback (interrupt) → conduct_interview (parallel) → write_report + write_introduction + write_conclusion → finalize_report
```

**Inner graph** (`InterviewState`) — one per analyst, runs in parallel:
```
ask_question → search_web + search_wikipedia (parallel) → answer_question → (loop via route_messages) → save_interview → write_section
```

### Key files

| File | Purpose |
|------|---------|
| `research_assistant.py` | All graph nodes, edges, prompts, and graph compilation |
| `common.py` | Shared Pydantic models: `Analyst`, `InterviewState` |
| `constants.py` | Model name, turn limits, word counts, separators |
| `graphs/interview.py` | Interview sub-graph definition |
| `tools/search_web.py` | Tavily search tool (returns 3 results) |
| `tools/search_wikipedia.py` | Wikipedia loader (returns 2 docs) |
| `tools/search_instructions.py` | Shared `SearchQuery` schema and system prompt |
| `langgraph.json` | Graph registration, CORS config, Python version |
| `docker-compose.yaml` | Docker compose configuration file |

### Human-in-the-Loop

The graph interrupts before `human_feedback`. The frontend detects the `__interrupt__` event in the stream, displays the created analysts, and lets the user modify them. Resuming sends `command: { resume: humanFeedback }` via the LangGraph SDK. Typing `"yes"` (case-insensitive) proceeds; any other value triggers analyst regeneration.

## Local Development

### Prerequisites

- [Docker](https://docs.docker.com/get-docker/)
- [LangGraph CLI](https://langchain-ai.github.io/langgraph/cloud/reference/cli/)

### API keys

Create `agent/.env`:

```bash
OPENAI_API_KEY=your_key
TAVILY_API_KEY=your_key
LANGSMITH_API_KEY=your_key
```

### Running

```bash
cd agent

# Option 1: Dev server with hot reload
langgraph up

# Option 2: Build image + docker compose
langgraph build -t research-assistant:latest
docker compose up
```

The API is available at `http://localhost:8123`. The graph name is `research_assistant`.

## API / Workflow Tests

`client/tests/` contains a pytest suite (`test_workflow.py`) that exercises the real LangGraph API end-to-end — no mocking. Each test creates its own thread against a running server and cleans it up afterward. Coverage includes:

- Thread creation returns a `thread_id`
- The initial run pauses at an `__interrupt__` with a non-empty analysts list (`name`/`role`/`affiliation` present)
- `max_analysts` is respected
- Non-`"yes"` feedback resumes the graph and produces a new interrupt (regeneration)
- Accepting analysts (`"yes"`) streams to completion and produces a `final_report` with `## Introduction`, a body section, and `## Conclusion`

All tests are marked `@pytest.mark.integration` (registered in `client/pytest.ini`, along with `asyncio_mode = auto`).

### Running locally

Requires a running server (`langgraph up`, or `docker compose up` after `langgraph build`):

```bash
cd client
pip install -r requirements.txt
LANGGRAPH_API_URL=http://localhost:8123 pytest -v -m integration
```

`LANGGRAPH_API_URL` defaults to `http://localhost:8123` if unset.

### Test history

The `test-image` CI job runs pytest with `--junitxml=results.xml`, then `client/scripts/update_test_history.py` parses that report and appends a row (date, commit, pass/fail status, test counts, duration) to [`client/TEST_HISTORY.md`](../client/TEST_HISTORY.md). On `master`, the updated table is committed back to the repo automatically, giving a running record of integration test results across builds.

## CI / Cloud Run Deployment

The backend pipeline (`.github/workflows/backend-pipeline.yaml`) triggers on any push to `agent/**` and can also be run manually via `workflow_dispatch`. It runs two sequential jobs:

### `build` job

1. Computes the image URI using the short commit SHA (`${GITHUB_SHA::7}`) and writes it to `$GITHUB_ENV`.
2. Authenticates to Google Cloud via [Workload Identity Federation](https://cloud.google.com/iam/docs/workload-identity-federation) (no long-lived service account key stored in GitHub).
3. Runs `langgraph build -t "$IMAGE_URI"` and pushes the image to Artifact Registry at `us-west1-docker.pkg.dev/<project>/cloud-run-source-deploy/research-assistant:<sha>`.

### `test-image` job

Runs after `build` succeeds (`needs: build`).

1. Re-authenticates to Google Cloud and pulls the image built by the `build` job.
2. Starts the containers using docker compose (`docker-compose.deploy.yml`) in detached mode and waits up to 60 seconds for `/ok` to respond.
3. Outputs container log on failure
4. Runs the [API/workflow integration test suite](#api--workflow-tests) (`pytest -v -m integration --junitxml=results.xml`) against the live container.
5. Outputs container log on failure
6. Appends a row to [`client/TEST_HISTORY.md`](#test-history) summarizing the run (`if: always()`, so it records both passing and failing runs).
7. On `master` only, commits the updated `TEST_HISTORY.md` back to the repo.
8. Runs the research client against the live container (`RESEARCH_TOPIC` and `REPORT_FILE` are defined as workflow-level env vars).
9. Outputs container log on failure
10. Evaluates the report using the LLM-as-judge evaluator.
11. On `master` only, retags the tested image as `:latest` in Artifact Registry.
12. Stops and removes the container (`if: always()` ensures cleanup on failure).

### `deploy` job

Runs after `test-image` succeeds (`needs: test-image`) and requires manual approval via a GitHub environment protection rule.

1. Re-authenticates to Google Cloud.
2. Deploys the image to Cloud Run: `gcloud run deploy`.
3. Tags the same image as `latest` in Artifact Registry.


### Rolling back the latest release

The pipeline tags each tested image with both a short SHA (`:<sha>`) and `:latest`. A rollback re-points Cloud Run traffic to a previous revision without redeploying.

**1. List recent revisions**

```bash
gcloud run revisions list \
  --service agent \
  --region us-west1 \
  --project <GCP_PROJECT_ID> \
  --format "table(name,status.conditions[0].lastTransitionTime,spec.containers[0].image)"
```

**2. Shift traffic to the previous revision**

```bash
gcloud run services update-traffic agent \
  --region us-west1 \
  --project <GCP_PROJECT_ID> \
  --to-revisions <REVISION_NAME>=100
```

Replace `<REVISION_NAME>` with the revision name from step 1 (e.g. `research-assistant-00005-abc`).

**3. (Optional) Re-tag the rolled-back image as `latest`**

If you want Artifact Registry's `:latest` tag to reflect the rolled-back version (so the next `gcloud run deploy` without an explicit tag uses the right image):

```bash
# Find the SHA tag for the revision's image, then:
gcloud container images add-tag \
  "us-west1-docker.pkg.dev/<GCP_PROJECT_ID>/cloud-run-source-deploy/research-assistant:<sha>" \
  "us-west1-docker.pkg.dev/<GCP_PROJECT_ID>/cloud-run-source-deploy/research-assistant:latest" \
  --quiet
```

### GitHub Actions secrets required

| Secret | Used by |
|---|---|
| `OPENAI_API_KEY` | LangGraph build + evaluation |
| `TAVILY_API_KEY` | LangGraph build |
| `LANGSMITH_API_KEY` | LangGraph build |
| `GCP_WORKLOAD_PROVIDER` | Workload Identity authentication |
| `GCP_SA_EMAIL` | Workload Identity authentication |
| `GCP_PROJECT_ID` | Artifact Registry image URI |
