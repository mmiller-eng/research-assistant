"""Append a row summarizing a JUnit XML test run to a markdown history table."""
import argparse
import datetime
import xml.etree.ElementTree as ET
from pathlib import Path

HEADER = (
    "| Date | Commit | Status | Total | Passed | Failed | Errors | Skipped | Duration (s) |\n"
    "|---|---|---|---|---|---|---|---|---|\n"
)


def parse_junit(junit_path: Path) -> dict:
    root = ET.parse(junit_path).getroot()
    suite = root if root.tag == "testsuite" else root.find("testsuite")

    total = int(suite.get("tests", 0))
    failures = int(suite.get("failures", 0))
    errors = int(suite.get("errors", 0))
    skipped = int(suite.get("skipped", 0))
    duration = float(suite.get("time", 0))

    return {
        "total": total,
        "passed": total - failures - errors - skipped,
        "failed": failures,
        "errors": errors,
        "skipped": skipped,
        "duration": duration,
    }


def format_row(results: dict, commit: str, run_url: str) -> str:
    status = "PASS" if results["failed"] == 0 and results["errors"] == 0 else "FAIL"
    date = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    commit_cell = f"[`{commit[:7]}`]({run_url})" if run_url else f"`{commit[:7]}`"

    return (
        f"| {date} | {commit_cell} | {status} | {results['total']} | "
        f"{results['passed']} | {results['failed']} | {results['errors']} | "
        f"{results['skipped']} | {results['duration']:.1f} |\n"
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--junit", required=True, type=Path, help="Path to JUnit XML report")
    parser.add_argument("--history", required=True, type=Path, help="Path to markdown history table to append to")
    parser.add_argument("--sha", required=True, help="Commit SHA for this run")
    parser.add_argument("--run-url", default="", help="URL of the CI run, used to link the commit cell")
    args = parser.parse_args()

    if not args.junit.exists():
        print(f"No JUnit report at {args.junit}, skipping history update (tests likely never ran).")
        return

    results = parse_junit(args.junit)
    row = format_row(results, args.sha, args.run_url)

    if not args.history.exists() or not args.history.read_text().strip():
        args.history.write_text("# Integration Test History\n\n" + HEADER + row)
    else:
        with args.history.open("a") as f:
            f.write(row)

    print(row.strip())


if __name__ == "__main__":
    main()
