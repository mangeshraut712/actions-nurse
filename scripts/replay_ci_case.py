"""Replay a public CI annotation and a synthetic control through the Action CLI."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run_rules(log: Path, report: Path) -> str:
    # Do not inherit cloud tokens, a workflow run ID, or GITHUB_OUTPUT.
    result = subprocess.run(
        [sys.executable, str(ROOT / "action/nurse_cli.py")],
        env={
            "NURSE_LOG_PATH": str(log),
            "NURSE_OUTPUT": str(report),
            "NURSE_RULES_ONLY": "1",
        },
        capture_output=True,
        text=True,
        check=True,
        timeout=15,
    )
    response = json.loads(result.stdout)
    if response["engine"] != "rules" or not report.is_file():
        raise RuntimeError("Replay did not produce a Rules report")
    return response["summary"]


def main() -> None:
    case_path = ROOT / "demo/real-ci/historic-docker-smoke-incident.json"
    case = json.loads(case_path.read_text(encoding="utf-8"))
    failed = case["failed_ci"]
    later = case["subsequent_ci"]
    with tempfile.TemporaryDirectory(prefix="actions-nurse-replay-") as work:
        work_path = Path(work)
        annotation = work_path / "annotation.txt"
        annotation.write_text(
            f'{failed["safe_signature"]}\n{failed["safe_annotation"]}\n', encoding="utf-8"
        )
        historic_summary = run_rules(annotation, work_path / "historic.md")
        fixture = ROOT / "fixtures/npm-typecheck.txt"
        control_summary = run_rules(fixture, work_path / "control.md")

    print(f'Historic run {failed["run_id"]} ({failed["outcome"]}; sanitized annotation only)')
    print(f"  Rules replay: {historic_summary}")
    print(f'  {failed["stage"]}: {failed["safe_signature"]} ({failed["safe_annotation"]})')
    print("  Cause: unknown. Next check: Inspect service startup logs before the health probe.")
    print(f'Later run {later["run_id"]} ({later["outcome"]}; recorded metadata, not replayed)')
    print(f"Synthetic TypeScript control\n  Rules replay: {control_summary}")
    for line in fixture.read_text(encoding="utf-8").splitlines():
        if "error TS2305:" in line:
            print(f"  {line}")
    print("  Next check: Compare the named imports with the exports of ./types and ./scoring.")
    print("No network, raw log, root-cause proof, or automatic repair.")


if __name__ == "__main__":
    main()
