---
id: 2
title: LLM-as-Judge Rigor
---

# LLM-as-Judge Rigor

## Description
Harden `evaluate_report.py` and the CI pipeline so the evaluator actually gates deploys. Two changes: (1) add a `--runs N` flag that runs the judge N times and computes a consensus score (mean per dimension, fails if std dev is too high indicating inconsistency), and (2) wire `--min-score` and `--runs` into the `backend-pipeline.yaml` evaluate step so the pipeline fails on low-quality reports. Also review and tighten the existing prompt/criteria for the relevance dimension.

## Acceptance Criteria
- `evaluate_report.py` accepts a `--runs N` argument (default `1`); when N > 1, it runs the judge N times, prints per-run scores, and reports the mean overall score
- When `--runs N` and `--min-score M` are both set, the decision uses the mean score across runs (not a single run)
- If any single run's overall score deviates from the mean by more than 5 points, the evaluator warns about high variance
- The CI `backend-pipeline.yaml` evaluate step passes `--min-score 20 --runs 3`
- A report that is clearly off-topic (e.g. empty or lorem ipsum) fails the pipeline
- The relevance dimension prompt is reviewed and, if too permissive, tightened so a tangential report cannot score 4+ on relevance

## Verification Steps
1. **Run**: `python client/evaluate_report.py "Why is the sky blue" --report client/report.md --runs 3 --min-score 20`
   **Expect**: Output shows 3 individual run scores, a mean score ≥ 20, exits 0

2. **Run**: `echo "This report is about bananas." | python client/evaluate_report.py "quantum computing" --runs 3 --min-score 20`
   **Expect**: Exits with code 1; stderr shows "FAIL: overall score X/30 is below minimum 20"

3. **Run**: `python client/evaluate_report.py "Why is the sky blue" --report client/report.md --runs 1`
   **Expect**: Backward-compatible single-run output identical to current behavior (no regression)

## Regression tests
- Single-run mode (`--runs 1`, the default) must produce identical output format to the current version
- `--min-score` without `--runs` still works (uses single run score as before)
- The `research_client.py` CLI is unaffected

## Technical Notes
- Run the judge in a loop: `results = [evaluate(topic, report, model) for _ in range(runs)]`
- Mean score: `mean_score = sum(overall_score(r) for r in results) / len(results)`
- Per-dimension mean scores for display: compute mean of each dimension's score across runs
- Variance warning threshold: if `max(overall_score(r) for r in results) - min(overall_score(r) for r in results) > 5`
- Keep backward compatibility: `--runs` defaults to 1, single-run path unchanged
- Relevance prompt review: check whether the current wording "Does the report directly and fully address the stated topic?" is strict enough; if it could award 4/5 to a tangential report, tighten it
- CI change: update the single `python evaluate_report.py` line in `backend-pipeline.yaml` test-image job
