"""API integration tests for the Research Assistant LangGraph workflow.

Each test creates its own thread, exercises the real API at LANGGRAPH_API_URL,
and cleans up the thread in a finally block to avoid accumulation.
"""

import pytest

GRAPH_NAME = "research_assistant"


async def _stream_run(
    client,
    thread_id: str,
    *,
    input_data: dict | None = None,
    command: dict | None = None,
) -> tuple[bool, list, str | None]:
    """Stream a run until completion or interrupt.

    Returns (was_interrupted, analysts, final_report).
    """
    was_interrupted = False
    analysts: list = []
    final_report: str | None = None

    kwargs: dict = {"stream_mode": "updates"}
    if input_data is not None:
        kwargs["input"] = input_data
    if command is not None:
        kwargs["command"] = command

    async for chunk in client.runs.stream(thread_id, GRAPH_NAME, **kwargs):
        if chunk.event == "error":
            raise RuntimeError(f"Stream error: {chunk.data}")
        if chunk.event != "updates" or not chunk.data:
            continue

        for node_name, node_data in chunk.data.items():
            if node_name == "create_analysts":
                analysts = node_data.get("analysts", [])
            elif node_name == "__interrupt__":
                was_interrupted = True
            elif node_name == "finalize_report":
                final_report = node_data.get("final_report")

    return was_interrupted, analysts, final_report


@pytest.mark.integration
async def test_thread_creation(client):
    """Thread creation returns a non-empty thread_id string."""
    thread = await client.threads.create()
    thread_id = thread["thread_id"]
    try:
        assert thread_id is not None, "thread_id should not be None"
        assert isinstance(thread_id, str), "thread_id should be a string"
        assert len(thread_id) > 0, "thread_id should be non-empty"
    finally:
        await client.threads.delete(thread_id)


@pytest.mark.integration
async def test_interrupt_fires_with_analysts(client):
    """Initial stream receives an __interrupt__ event with a non-empty analysts list.

    Each analyst must have name, role, and affiliation fields.
    """
    thread = await client.threads.create()
    thread_id = thread["thread_id"]
    try:
        interrupted, analysts, _ = await _stream_run(
            client,
            thread_id,
            input_data={"topic": "quantum computing", "max_analysts": 2},
        )

        assert interrupted, "Expected an __interrupt__ event from the graph"
        assert len(analysts) > 0, "Expected a non-empty analysts list at the interrupt"

        for analyst in analysts:
            print(
                f"  Analyst: {analyst.get('name')} — "
                f"{analyst.get('role')}, {analyst.get('affiliation')}"
            )
            assert "name" in analyst, f"Analyst missing 'name' field: {analyst}"
            assert "role" in analyst, f"Analyst missing 'role' field: {analyst}"
            assert "affiliation" in analyst, f"Analyst missing 'affiliation' field: {analyst}"
    finally:
        await client.threads.delete(thread_id)


@pytest.mark.integration
async def test_analyst_count(client):
    """max_analysts=2 input produces exactly 2 analysts at the interrupt."""
    thread = await client.threads.create()
    thread_id = thread["thread_id"]
    try:
        _, analysts, _ = await _stream_run(
            client,
            thread_id,
            input_data={"topic": "climate tech", "max_analysts": 2},
        )

        assert len(analysts) == 2, (
            f"Expected exactly 2 analysts for max_analysts=2, got {len(analysts)}"
        )
    finally:
        await client.threads.delete(thread_id)


@pytest.mark.integration
async def test_hitl_non_yes_feedback(client):
    """Sending non-yes feedback resumes the graph and produces a new interrupt with regenerated analysts."""
    thread = await client.threads.create()
    thread_id = thread["thread_id"]
    try:
        # Initial run — graph pauses at human_feedback interrupt
        interrupted, analysts_1, _ = await _stream_run(
            client,
            thread_id,
            input_data={"topic": "AI safety", "max_analysts": 2},
        )
        assert interrupted, "Expected initial __interrupt__ event"
        assert len(analysts_1) > 0, "Expected analysts at initial interrupt"

        # Resume with non-yes feedback — mirrors research_client.py HITL loop
        feedback = "Please focus more on policy implications"
        await client.threads.update_state(
            thread_id,
            values={"human_analyst_feedback": feedback},
        )
        interrupted_2, analysts_2, _ = await _stream_run(
            client,
            thread_id,
            command={"resume": feedback},
        )

        assert interrupted_2, "Expected a new __interrupt__ event after non-yes feedback"
        assert len(analysts_2) > 0, "Expected non-empty analysts list after regeneration"
    finally:
        await client.threads.delete(thread_id)


@pytest.mark.integration
async def test_report_structure(client):
    """Accepting analysts streams to completion and produces a correctly structured report.

    The report must contain:
    - At least one H1 heading (# )
    - ## Introduction section
    - ## Conclusion section
    - At least one additional ## body section
    """
    thread = await client.threads.create()
    thread_id = thread["thread_id"]
    try:
        # Initial run — wait for interrupt
        interrupted, _, _ = await _stream_run(
            client,
            thread_id,
            input_data={"topic": "renewable energy", "max_analysts": 2},
        )
        assert interrupted, "Expected initial __interrupt__ event"

        # Accept analysts and let the graph run to completion
        await client.threads.update_state(
            thread_id,
            values={"human_analyst_feedback": "yes"},
        )
        _, _, final_report = await _stream_run(
            client,
            thread_id,
            command={"resume": "yes"},
        )

        assert final_report is not None, "Expected a final_report in finalize_report output"

        # H1 heading (Architect brief requirement)
        assert "# " in final_report, "Expected at least one H1 heading (# ) in the report"

        # Required structural sections
        assert "## Introduction" in final_report, "Expected '## Introduction' section"
        assert "## Conclusion" in final_report, "Expected '## Conclusion' section"

        # At least one ## body section beyond Introduction and Conclusion
        h2_sections = [
            line.strip()
            for line in final_report.splitlines()
            if line.strip().startswith("## ")
        ]
        body_sections = [
            s for s in h2_sections
            if s not in ("## Introduction", "## Conclusion")
        ]
        assert len(body_sections) >= 1, (
            f"Expected at least one ## body section beyond Introduction and Conclusion; "
            f"found sections: {h2_sections}"
        )
    finally:
        await client.threads.delete(thread_id)
