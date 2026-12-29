"""Export Actions Nurse with only the files needed by the offline skill."""
import argparse
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parents[1]
RUNTIME = (
    "LICENSE",
    "action/nurse_cli.py",
    "scripts/replay_ci_case.py",
    "fixtures/npm-typecheck.txt",
    "demo/real-ci/historic-docker-smoke-incident.json",
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path, help="New skill directory")
    dest = parser.parse_args().destination
    try:
        dest.mkdir(parents=True)
    except FileExistsError:
        parser.error(f"Destination already exists: {dest}. Choose a new directory.")
    for path in RUNTIME:
        target = dest / path
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / path, target)
    for path in ("agents/openai.yaml", "references/examples.md", "references/public-run.md", "SKILL.md"):
        target = dest / path
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / "skills/actions-nurse" / path, target)


if __name__ == "__main__":
    main()
