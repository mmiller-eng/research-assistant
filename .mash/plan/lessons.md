# Lessons Learned

<!-- Auto-populated by MASH after each completed feature or defect fix. -->
<!-- Captures operational experience: what worked, what didn't, what to watch out for. -->
<!-- For conventions and patterns, see architecture.md instead. -->

## Implementation Patterns
<!-- Lessons about failed/successful approaches, tool pitfalls, environment quirks -->

## QA & Verification
<!-- Lessons about testing gaps, verification approaches, common QA issues -->

### L-001: Mark infrastructure-dependent verification steps as CI-only in the feature spec
- **Source**: feature-1
- **Type**: pitfall
- **Context**: Adding a pytest integration test suite that requires a running LangGraph server (Docker + API keys)
- **Lesson**: Verification steps that require `langgraph up`, Docker, or external API keys cannot be run by the QA agent and trigger QA_FAIL on an environment constraint rather than a code defect. Feature specs for integration tests should explicitly annotate which steps are CI-only so QA agents know upfront what can and cannot be verified locally.
- **Tags**: integration-tests, langgraph, qa-environment, verification-steps

### L-002: Write acceptance criteria for LLM outputs in deterministic, observable terms
- **Source**: feature-1
- **Type**: pitfall
- **Context**: Acceptance criterion asserted "different analysts" after non-yes feedback — LLM non-determinism means the model could regenerate identical names
- **Lesson**: Acceptance criteria that assert specific non-deterministic LLM output values (e.g., "different analysts", "improved wording") create ARCH_FAIL gaps that cannot be closed by a live server run. Assert the deterministic signal instead: "a new interrupt fires with a non-empty analysts list." Reserve qualitative judgments for human review notes.
- **Tags**: llm, non-determinism, acceptance-criteria, hitl
