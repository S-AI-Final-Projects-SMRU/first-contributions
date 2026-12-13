#!/usr/bin/env python3
"""Verify Issue #8 (R03-T008): guide unittest suite, amend scenario, omission fail, and docs."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tests.guides.test_amending_a_commit import (  # noqa: E402
    build_isolated_env,
    run_amending_scenario,
    run_git,
)

DOC_PATH = REPO_ROOT / "docs/additional-material/git_workflow_scenarios/amending-a-commit.md"
TEST_REL_PATH = "tests/guides/test_amending_a_commit.py"
UNITTEST_CMD = ["python3", "-m", "unittest", TEST_REL_PATH]


def verify_doc_anchors() -> dict[str, Any]:
    """Validate that the guide preserves original headings/anchors and links the test."""
    assert DOC_PATH.is_file(), f"Missing documentation file: {DOC_PATH}"
    content = DOC_PATH.read_text(encoding="utf-8")

    required_anchors = [
        "# Amending a Commit",
        "## Changing a recent commit message after pushing to GitHub.",
        "## Modifying a single commit",
        "## Modifying commits on remote",
        "git commit --amend -m",
        "git push --force",
        "--force-with-lease",
        "## Verifying this guide",
        TEST_REL_PATH,
        " ".join(UNITTEST_CMD),
    ]
    missing = [anchor for anchor in required_anchors if anchor not in content]
    assert not missing, f"Documentation missing required anchors: {missing}"

    linked_target = (DOC_PATH.parent / "../../../tests/guides/test_amending_a_commit.py").resolve()
    expected_target = (REPO_ROOT / TEST_REL_PATH).resolve()
    assert linked_target == expected_target and linked_target.is_file(), (
        f"Broken relative doc link: resolved {linked_target}, expected {expected_target}"
    )

    return {
        "doc_path": DOC_PATH.relative_to(REPO_ROOT).as_posix(),
        "anchors_checked": required_anchors,
        "missing_anchors": missing,
        "relative_link_valid": True,
    }


def verify_child_failure_and_cleanup() -> dict[str, Any]:
    """Verify non-zero Git subprocess failure propagates and TemporaryDirectory cleans up."""
    temp_path: Path | None = None
    caught_returncode: int | None = None
    caught_stderr = ""

    try:
        with tempfile.TemporaryDirectory() as tmp_dir:
            temp_path = Path(tmp_dir)
            home_dir = temp_path / "home"
            home_dir.mkdir()
            (home_dir / ".gitconfig").write_text("", encoding="utf-8")
            repo = temp_path / "repo"
            repo.mkdir()
            env = build_isolated_env(home_dir)

            run_git(["init", "-b", "main"], repo, env)
            # Trigger a child failure that unwinds the TemporaryDirectory context manager.
            run_git(["rev-parse", "--verify", "refs/heads/nonexistent-branch"], repo, env)
    except subprocess.CalledProcessError as exc:
        caught_returncode = exc.returncode
        caught_stderr = (exc.stderr or "").strip()

    assert caught_returncode is not None and caught_returncode != 0, (
        "Expected subprocess.CalledProcessError on failing Git subprocess"
    )
    assert temp_path is not None and not temp_path.exists(), (
        f"Expected TemporaryDirectory {temp_path} to be removed after exception unwind"
    )

    return {
        "called_process_error_raised": True,
        "returncode": caught_returncode,
        "stderr": caught_stderr,
        "temp_dir_path": str(temp_path),
        "temp_dir_cleaned_up": not temp_path.exists(),
    }


def verify_all() -> dict[str, Any]:
    """Run unittest subprocess, isolated scenario checks, omission proof, and doc checks."""
    git_version = subprocess.run(
        ["git", "--version"],
        cwd=REPO_ROOT,
        text=True,
        encoding="utf-8",
        capture_output=True,
        check=True,
    ).stdout.strip()
    python_version = f"Python {sys.version.split()[0]}"

    # 1. Run `python3 -m unittest tests/guides/test_amending_a_commit.py` via subprocess.
    unittest_proc = subprocess.run(
        [sys.executable, "-m", "unittest", TEST_REL_PATH],
        cwd=REPO_ROOT,
        text=True,
        encoding="utf-8",
        capture_output=True,
        check=True,
    )
    unittest_combined = "\n".join(
        part for part in (unittest_proc.stdout.strip(), unittest_proc.stderr.strip()) if part
    )
    assert unittest_proc.returncode == 0, "Expected unittest exit code 0"
    assert "Ran 3 tests" in unittest_combined and "OK" in unittest_combined, (
        f"Unexpected unittest output: {unittest_combined!r}"
    )

    # 2. Direct execution of happy-path scenario.
    happy = run_amending_scenario(omit_amend=False)
    for key, expected_val in happy["expected"].items():
        actual_val = happy["actual"][key]
        assert actual_val == expected_val, (
            f"Happy-path mismatch for {key}: expected {expected_val!r}, got {actual_val!r}"
        )
    assert not Path(happy["temp_dir_path"]).exists(), (
        f"Expected scenario TemporaryDirectory {happy['temp_dir_path']} to be removed"
    )

    # 3. Deliberate omission proof (`omit_amend=True` must raise AssertionError).
    omission_failed_as_expected = False
    omission_error_message = ""
    try:
        run_amending_scenario(omit_amend=True)
    except AssertionError as exc:
        omission_failed_as_expected = True
        omission_error_message = str(exc)

    assert omission_failed_as_expected, (
        "Deliberate omission (`omit_amend=True`) unexpectedly passed instead of raising AssertionError"
    )
    assert "git commit --amend" in omission_error_message, (
        f"Unexpected omission error message: {omission_error_message!r}"
    )

    # 4. Child-failure propagation & TemporaryDirectory unwind cleanup proof.
    cleanup_proof = verify_child_failure_and_cleanup()

    # 5. Documentation anchor and reference verification.
    doc_check = verify_doc_anchors()

    return {
        "task": "R03-T008",
        "status": "PASS",
        "tool_versions": {
            "git": git_version,
            "python": python_version,
        },
        "inputs": {
            "author": happy["author"],
            "initial_branch": "main",
            "remote_type": "bare local repository via file:// URL (origin)",
            "commits": {
                "A": {"oid": happy["commits"]["A"], "summary": "creates notes.txt with 'alpha\\n'"},
                "B": {
                    "oid": happy["commits"]["B"],
                    "summary": "appends 'beta\\n' to notes.txt; branch topic created at B",
                },
                "C": {"oid": happy["commits"]["C"], "summary": "adds todo.txt with 'one\\n' on main"},
            },
            "amended_commit": {
                "oid": happy["commits"]["C_amended"],
                "message": "Add todo.txt with two items",
                "change": "appended 'two\\n' to todo.txt and amended Commit C",
            },
        },
        "unittest_run": {
            "command": " ".join(UNITTEST_CMD),
            "returncode": unittest_proc.returncode,
            "output": unittest_combined,
        },
        "happy_path": {
            "expected": happy["expected"],
            "actual": happy["actual"],
            "final_refs": happy["final_refs"],
            "temp_dir_path": happy["temp_dir_path"],
        },
        "deliberate_omission": {
            "omit_amend": True,
            "expected_failure": True,
            "actual_failed": omission_failed_as_expected,
            "assertion_error": omission_error_message,
        },
        "child_failure_and_cleanup": cleanup_proof,
        "doc_validation": doc_check,
    }


def print_summary(report: dict[str, Any]) -> None:
    """Print a concise human-readable verification summary."""
    tools = report["tool_versions"]
    commits = report["inputs"]["commits"]
    amended = report["inputs"]["amended_commit"]
    actual = report["happy_path"]["actual"]
    omission = report["deliberate_omission"]
    cleanup = report["child_failure_and_cleanup"]

    print("=== R03-T008 Amending a Commit Verification Summary ===")
    print(f"Tool versions : {tools['git']} | {tools['python']}")
    print(f"Unittest      : `{report['unittest_run']['command']}` -> rc={report['unittest_run']['returncode']}")
    print("Captured dynamic object IDs:")
    print(f"  - Commit A        : {commits['A']['oid']}")
    print(f"  - Commit B / topic: {commits['B']['oid']}")
    print(f"  - Commit C (orig) : {commits['C']['oid']}")
    print(f"  - C_amended       : {amended['oid']} (count={actual['main_commit_count']}, parent==B)")
    print(
        f"Push behavior : non-force rc={actual['non_force_push_returncode']}, "
        f"--force-with-lease rc={actual['force_with_lease_returncode']}"
    )
    print(
        f"Omission check: omit_amend=True failed as expected ({omission['actual_failed']})"
    )
    print(
        f"Cleanup check : CalledProcessError rc={cleanup['returncode']}, "
        f"temp_dir_cleaned_up={cleanup['temp_dir_cleaned_up']}"
    )
    print(
        f"Doc check     : {len(report['doc_validation']['anchors_checked'])} anchors verified, "
        f"link_valid={report['doc_validation']['relative_link_valid']}"
    )
    print("RESULT: PASS (all checks succeeded)")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse CLI options."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--json-out",
        type=Path,
        default=None,
        help="Optional path to write full JSON verification results.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Execute all R03-T008 checks and print summary."""
    args = parse_args(argv)
    try:
        report = verify_all()
        if args.json_out is not None:
            args.json_out.parent.mkdir(parents=True, exist_ok=True)
            args.json_out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print_summary(report)
        return 0
    except (AssertionError, subprocess.CalledProcessError) as exc:
        print(f"RESULT: FAIL ({exc})", file=sys.stderr)
        if isinstance(exc, subprocess.CalledProcessError):
            if exc.stdout:
                print(f"stdout:\n{exc.stdout}", file=sys.stderr)
            if exc.stderr:
                print(f"stderr:\n{exc.stderr}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
