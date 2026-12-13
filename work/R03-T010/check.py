#!/usr/bin/env python3
"""Verify `gitflow.md` exercise (`git branch develop`, `git push -u origin develop`) and docs."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
DOC_PATH = REPO_ROOT / "docs/additional-material/git_workflow_scenarios/gitflow.md"
AUTHOR_NAME = "Course Student"
AUTHOR_EMAIL = "student@example.invalid"
AUTHOR_IDENTITY = f"{AUTHOR_NAME} <{AUTHOR_EMAIL}>"


def build_isolated_env(home_dir: Path) -> dict[str, str]:
    """Return an environment isolated from host global/system Git configuration."""
    stripped_exact = {
        "GIT_CONFIG",
        "GIT_CONFIG_GLOBAL",
        "GIT_CONFIG_SYSTEM",
        "GIT_CONFIG_NOSYSTEM",
        "GIT_CONFIG_PARAMETERS",
        "GIT_CONFIG_COUNT",
        "GIT_DIR",
        "GIT_WORK_TREE",
        "GIT_INDEX_FILE",
        "GIT_OBJECT_DIRECTORY",
        "GIT_ALTERNATE_OBJECT_DIRECTORIES",
    }
    env = {
        key: value
        for key, value in os.environ.items()
        if not key.startswith("GIT_AUTHOR_")
        and not key.startswith("GIT_COMMITTER_")
        and key not in stripped_exact
    }
    env["HOME"] = str(home_dir)
    env["XDG_CONFIG_HOME"] = str(home_dir / ".config")
    env["GIT_CONFIG_GLOBAL"] = str(home_dir / ".gitconfig")
    env["GIT_CONFIG_SYSTEM"] = os.devnull
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    env["GIT_TERMINAL_PROMPT"] = "0"
    return env


def run_git(
    args: list[str],
    cwd: Path,
    env: dict[str, str],
    *,
    check: bool = True,
) -> subprocess.CompletedProcess[str]:
    """Execute a Git subcommand with UTF-8 output capture."""
    return subprocess.run(
        ["git", *args],
        cwd=cwd,
        env=env,
        text=True,
        encoding="utf-8",
        capture_output=True,
        check=check,
    )


def rev_parse(repo: Path, env: dict[str, str], *args: str) -> str:
    """Resolve a revision or ref dynamically via `git rev-parse`."""
    return run_git(["rev-parse", *args], repo, env).stdout.strip()


def symbolic_ref(repo: Path, env: dict[str, str], ref: str = "HEAD") -> str:
    """Return the full symbolic ref target."""
    return run_git(["symbolic-ref", ref], repo, env).stdout.strip()


def ref_exists(repo: Path, env: dict[str, str], ref: str) -> bool:
    """Return True if an exact Git ref exists, checking exit code explicitly."""
    res = run_git(["show-ref", "--verify", "--quiet", ref], repo, env, check=False)
    assert res.returncode in (0, 1), (
        f"`git show-ref --verify --quiet {ref}` failed unexpectedly "
        f"(rc={res.returncode}): {res.stderr}"
    )
    return res.returncode == 0


def show_refs(repo: Path, env: dict[str, str]) -> dict[str, str]:
    """Return a sorted mapping of full ref names to object IDs."""
    res = run_git(["show-ref"], repo, env, check=False)
    assert res.returncode in (0, 1), (
        f"`git show-ref` failed unexpectedly (rc={res.returncode}): {res.stderr}"
    )
    refs: dict[str, str] = {}
    for line in res.stdout.strip().splitlines():
        oid, ref = line.split(" ", 1)
        refs[ref] = oid
    return dict(sorted(refs.items()))


def status_porcelain(repo: Path, env: dict[str, str]) -> str:
    """Return `git status --porcelain` without stripping leading status columns."""
    return run_git(["status", "--porcelain"], repo, env).stdout.rstrip("\n")


def local_config_get(repo: Path, env: dict[str, str], key: str) -> str | None:
    """Return local Git config value for `key`, or None if unset."""
    res = run_git(["config", "--local", "--get", key], repo, env, check=False)
    assert res.returncode in (0, 1), (
        f"`git config --local --get {key}` failed unexpectedly "
        f"(rc={res.returncode}): {res.stderr}"
    )
    return res.stdout.strip() if res.returncode == 0 else None


def capture_snapshot(local_repo: Path, origin_repo: Path, env: dict[str, str]) -> dict[str, Any]:
    """Capture local and bare-remote refs, tracking config, and working-tree status."""
    upstream_res = run_git(
        ["rev-parse", "--abbrev-ref", "develop@{upstream}"], local_repo, env, check=False
    )
    develop_upstream = upstream_res.stdout.strip() if upstream_res.returncode == 0 else None
    return {
        "head_symbolic_ref": symbolic_ref(local_repo, env, "HEAD"),
        "head_oid": rev_parse(local_repo, env, "HEAD"),
        "local_refs": show_refs(local_repo, env),
        "origin_bare_refs": show_refs(origin_repo, env),
        "tracking_config": {
            "branch.develop.remote": local_config_get(local_repo, env, "branch.develop.remote"),
            "branch.develop.merge": local_config_get(local_repo, env, "branch.develop.merge"),
            "develop@{upstream}": develop_upstream,
        },
        "diff_cached_name_only": run_git(["diff", "--cached", "--name-only"], local_repo, env).stdout.strip(),
        "status_porcelain": status_porcelain(local_repo, env),
    }


def record_check(
    checks: list[dict[str, Any]],
    stage: str,
    name: str,
    expected: Any,
    actual: Any,
) -> None:
    """Assert expected == actual and record a structured check entry."""
    assert actual == expected, f"[{stage}] {name}: expected {expected!r}, got {actual!r}"
    checks.append(
        {
            "stage": stage,
            "name": name,
            "expected": expected,
            "actual": actual,
            "passed": True,
        }
    )


def verify_doc_integrity() -> dict[str, Any]:
    """Verify original headings/anchors and the new prediction-and-verification exercise."""
    assert DOC_PATH.is_file(), f"Missing documentation file: {DOC_PATH}"
    text = DOC_PATH.read_text(encoding="utf-8")

    required_anchors = [
        "# Gitflow",
        "<br />",
        "## Implementation",
        "## Advantages",
        "## Disadvantages",
        "## Summary",
        "git branch develop",
        "git push -u origin develop",
        "git flow init",
        "Prediction-and-Verification Exercise",
        "refs/heads/develop",
        "refs/remotes/origin/develop",
        "git symbolic-ref HEAD",
        "git rev-parse --abbrev-ref develop@{upstream}",
        "branch.develop.remote",
        "branch.develop.merge",
    ]
    missing = [anchor for anchor in required_anchors if anchor not in text]
    assert not missing, f"Documentation missing required anchors: {missing}"

    return {
        "doc_path": DOC_PATH.relative_to(REPO_ROOT).as_posix(),
        "anchors_checked": required_anchors,
        "missing_anchors": missing,
    }


def verify_gitflow_exercise() -> dict[str, Any]:
    """Create temp local + bare remote repos and verify every Gitflow state transition."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_path = Path(tmp_dir)
        home_dir = tmp_path / "home"
        home_dir.mkdir()
        (home_dir / ".gitconfig").write_text("", encoding="utf-8")
        env = build_isolated_env(home_dir)

        git_version = run_git(["--version"], tmp_path, env).stdout.strip()
        python_version = f"Python {sys.version.split()[0]}"

        origin_repo = tmp_path / "origin.git"
        local_repo = tmp_path / "local"
        origin_repo.mkdir()
        local_repo.mkdir()

        run_git(["init", "--bare", "-b", "main"], origin_repo, env)
        origin_url = origin_repo.as_uri()

        run_git(["init", "-b", "main"], local_repo, env)
        run_git(["config", "--local", "user.name", AUTHOR_NAME], local_repo, env)
        run_git(["config", "--local", "user.email", AUTHOR_EMAIL], local_repo, env)
        run_git(["config", "--local", "commit.gpgsign", "false"], local_repo, env)
        run_git(["remote", "add", "origin", origin_url], local_repo, env)

        global_cfg = run_git(["config", "--list", "--global"], local_repo, env)
        assert global_cfg.stdout.strip() == "", (
            f"Expected empty isolated global config, got {global_cfg.stdout!r}"
        )

        # Commit A: notes.txt = "alpha\n"
        notes_path = local_repo / "notes.txt"
        notes_path.write_text("alpha\n", encoding="utf-8")
        run_git(["add", "notes.txt"], local_repo, env)
        run_git(["commit", "-m", "Commit A: create notes.txt"], local_repo, env)
        commit_a = rev_parse(local_repo, env, "HEAD")

        # Commit B: append "beta\n" to notes.txt; create branch topic at B
        with notes_path.open("a", encoding="utf-8") as handle:
            handle.write("beta\n")
        run_git(["add", "notes.txt"], local_repo, env)
        run_git(["commit", "-m", "Commit B: append beta to notes.txt"], local_repo, env)
        commit_b = rev_parse(local_repo, env, "HEAD")
        run_git(["branch", "topic", commit_b], local_repo, env)

        # Commit C: add todo.txt = "one\n" on main
        todo_path = local_repo / "todo.txt"
        todo_path.write_text("one\n", encoding="utf-8")
        run_git(["add", "todo.txt"], local_repo, env)
        run_git(["commit", "-m", "Commit C: add todo.txt"], local_repo, env)
        commit_c = rev_parse(local_repo, env, "HEAD")
        tree_c = rev_parse(local_repo, env, f"{commit_c}^{{tree}}")

        for label, cid in (("A", commit_a), ("B", commit_b), ("C", commit_c)):
            author = run_git(["show", "-s", "--format=%an <%ae>", cid], local_repo, env).stdout.strip()
            assert author == AUTHOR_IDENTITY, (
                f"Expected author {AUTHOR_IDENTITY!r} on Commit {label}, got {author!r}"
            )

        # Push main and topic to bare origin.git while keeping HEAD on refs/heads/main at C.
        run_git(["push", "origin", "main", "topic"], local_repo, env)

        checks: list[dict[str, Any]] = []

        # --- Stage 1: Initial state ---
        initial_snap = capture_snapshot(local_repo, origin_repo, env)
        record_check(checks, "stage_1_initial", "head_symbolic_ref", "refs/heads/main", initial_snap["head_symbolic_ref"])
        record_check(checks, "stage_1_initial", "head_oid", commit_c, initial_snap["head_oid"])
        record_check(checks, "stage_1_initial", "refs_heads_topic", commit_b, initial_snap["local_refs"]["refs/heads/topic"])
        record_check(checks, "stage_1_initial", "local_develop_exists", False, ref_exists(local_repo, env, "refs/heads/develop"))
        record_check(checks, "stage_1_initial", "origin_tracking_develop_exists", False, ref_exists(local_repo, env, "refs/remotes/origin/develop"))
        record_check(checks, "stage_1_initial", "bare_origin_main", commit_c, initial_snap["origin_bare_refs"]["refs/heads/main"])
        record_check(checks, "stage_1_initial", "bare_origin_topic", commit_b, initial_snap["origin_bare_refs"]["refs/heads/topic"])
        record_check(checks, "stage_1_initial", "bare_origin_develop_exists", False, ref_exists(origin_repo, env, "refs/heads/develop"))
        record_check(checks, "stage_1_initial", "status_porcelain", "", initial_snap["status_porcelain"])

        # --- Stage 2: After `git branch develop` ---
        res_branch = run_git(["branch", "develop"], local_repo, env)
        after_branch_snap = capture_snapshot(local_repo, origin_repo, env)
        develop_tree = rev_parse(local_repo, env, "refs/heads/develop^{tree}")

        record_check(checks, "stage_2_branch_develop", "exit_code", 0, res_branch.returncode)
        record_check(checks, "stage_2_branch_develop", "refs_heads_develop_oid", commit_c, after_branch_snap["local_refs"]["refs/heads/develop"])
        record_check(checks, "stage_2_branch_develop", "develop_matches_main", after_branch_snap["local_refs"]["refs/heads/main"], after_branch_snap["local_refs"]["refs/heads/develop"])
        record_check(checks, "stage_2_branch_develop", "develop_tree_equals_C_tree", tree_c, develop_tree)
        record_check(checks, "stage_2_branch_develop", "head_symbolic_ref_unchanged", "refs/heads/main", after_branch_snap["head_symbolic_ref"])
        record_check(checks, "stage_2_branch_develop", "diff_cached_name_only", "", after_branch_snap["diff_cached_name_only"])
        record_check(checks, "stage_2_branch_develop", "status_porcelain", "", after_branch_snap["status_porcelain"])
        record_check(checks, "stage_2_branch_develop", "notes_txt_content", "alpha\nbeta\n", notes_path.read_text(encoding="utf-8"))
        record_check(checks, "stage_2_branch_develop", "todo_txt_content", "one\n", todo_path.read_text(encoding="utf-8"))
        record_check(checks, "stage_2_branch_develop", "refs_heads_topic_untouched", commit_b, after_branch_snap["local_refs"]["refs/heads/topic"])
        record_check(checks, "stage_2_branch_develop", "origin_tracking_develop_exists", False, ref_exists(local_repo, env, "refs/remotes/origin/develop"))
        record_check(checks, "stage_2_branch_develop", "bare_origin_develop_exists", False, ref_exists(origin_repo, env, "refs/heads/develop"))
        record_check(checks, "stage_2_branch_develop", "branch_develop_remote_unset", None, after_branch_snap["tracking_config"]["branch.develop.remote"])
        record_check(checks, "stage_2_branch_develop", "branch_develop_merge_unset", None, after_branch_snap["tracking_config"]["branch.develop.merge"])

        # --- Stage 3: After `git push -u origin develop` ---
        res_push = run_git(["push", "-u", "origin", "develop"], local_repo, env)
        after_push_snap = capture_snapshot(local_repo, origin_repo, env)

        record_check(checks, "stage_3_push_u_develop", "exit_code", 0, res_push.returncode)
        record_check(checks, "stage_3_push_u_develop", "bare_origin_develop_oid", commit_c, after_push_snap["origin_bare_refs"]["refs/heads/develop"])
        record_check(checks, "stage_3_push_u_develop", "local_origin_tracking_develop_oid", commit_c, after_push_snap["local_refs"]["refs/remotes/origin/develop"])
        record_check(checks, "stage_3_push_u_develop", "branch_develop_remote", "origin", after_push_snap["tracking_config"]["branch.develop.remote"])
        record_check(checks, "stage_3_push_u_develop", "branch_develop_merge", "refs/heads/develop", after_push_snap["tracking_config"]["branch.develop.merge"])
        record_check(checks, "stage_3_push_u_develop", "develop_upstream_abbrev", "origin/develop", after_push_snap["tracking_config"]["develop@{upstream}"])
        record_check(checks, "stage_3_push_u_develop", "head_symbolic_ref_unchanged", "refs/heads/main", after_push_snap["head_symbolic_ref"])
        record_check(checks, "stage_3_push_u_develop", "head_oid_unchanged", commit_c, after_push_snap["head_oid"])
        record_check(checks, "stage_3_push_u_develop", "diff_cached_name_only", "", after_push_snap["diff_cached_name_only"])
        record_check(checks, "stage_3_push_u_develop", "status_porcelain", "", after_push_snap["status_porcelain"])
        record_check(checks, "stage_3_push_u_develop", "notes_txt_content", "alpha\nbeta\n", notes_path.read_text(encoding="utf-8"))
        record_check(checks, "stage_3_push_u_develop", "todo_txt_content", "one\n", todo_path.read_text(encoding="utf-8"))
        record_check(checks, "stage_3_push_u_develop", "local_main_unchanged", commit_c, after_push_snap["local_refs"]["refs/heads/main"])
        record_check(checks, "stage_3_push_u_develop", "local_topic_unchanged", commit_b, after_push_snap["local_refs"]["refs/heads/topic"])
        record_check(checks, "stage_3_push_u_develop", "bare_origin_main_unchanged", commit_c, after_push_snap["origin_bare_refs"]["refs/heads/main"])
        record_check(checks, "stage_3_push_u_develop", "bare_origin_topic_unchanged", commit_b, after_push_snap["origin_bare_refs"]["refs/heads/topic"])

        # --- Stage 4: Documentation integrity ---
        doc_check = verify_doc_integrity()
        record_check(checks, "stage_4_doc_integrity", "missing_anchors", [], doc_check["missing_anchors"])

        return {
            "task": "R03-T010",
            "status": "PASS",
            "tool_versions": {
                "git": git_version,
                "python": python_version,
            },
            "inputs": {
                "author": AUTHOR_IDENTITY,
                "initial_branch": "main",
                "remote_type": "local bare repository (origin.git) via file:// URL",
                "isolated_git_config": {
                    "GIT_CONFIG_NOSYSTEM": "1",
                    "GIT_CONFIG_SYSTEM": os.devnull,
                    "GIT_CONFIG_GLOBAL": "<temp_home>/.gitconfig",
                    "local_user_name": AUTHOR_NAME,
                    "local_user_email": AUTHOR_EMAIL,
                },
                "commits": {
                    "A": {"oid": commit_a, "summary": "creates notes.txt with 'alpha\\n'"},
                    "B": {"oid": commit_b, "summary": "appends 'beta\\n' to notes.txt; branch topic at B"},
                    "C": {"oid": commit_c, "tree": tree_c, "summary": "adds todo.txt with 'one\\n' on main"},
                },
            },
            "snapshots": {
                "initial": initial_snap,
                "after_branch_develop": after_branch_snap,
                "after_push_u_origin_develop": after_push_snap,
            },
            "checks": checks,
            "doc_validation": doc_check,
        }


def print_summary(report: dict[str, Any]) -> None:
    """Print a concise human-readable verification summary."""
    tools = report["tool_versions"]
    commits = report["inputs"]["commits"]
    after_push = report["snapshots"]["after_push_u_origin_develop"]
    print("=== R03-T010 Gitflow Exercise Verification Summary ===")
    print(f"Tool versions : {tools['git']} | {tools['python']}")
    print(f"Author        : {report['inputs']['author']}")
    print("Captured dynamic object IDs:")
    print(f"  - Commit A        : {commits['A']['oid']}")
    print(f"  - Commit B / topic: {commits['B']['oid']}")
    print(f"  - Commit C / main : {commits['C']['oid']} (tree={commits['C']['tree']})")
    print(
        f"Develop state : HEAD={after_push['head_symbolic_ref']}, "
        f"develop={after_push['local_refs']['refs/heads/develop'][:7]}, "
        f"origin/develop={after_push['local_refs']['refs/remotes/origin/develop'][:7]}, "
        f"upstream={after_push['tracking_config']['develop@{upstream}']}"
    )
    print(
        f"Tracking cfg  : remote={after_push['tracking_config']['branch.develop.remote']}, "
        f"merge={after_push['tracking_config']['branch.develop.merge']}"
    )
    print(
        f"Doc anchors   : {len(report['doc_validation']['anchors_checked'])} verified, "
        f"missing={len(report['doc_validation']['missing_anchors'])}"
    )
    print(f"Checks passed : {len(report['checks'])}/{len(report['checks'])}")
    print("RESULT: PASS (all assertions succeeded)")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse CLI options."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--json-out",
        type=Path,
        default=None,
        help="Optional path to write full JSON results.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Run checks and emit summary output."""
    args = parse_args(argv)
    try:
        report = verify_gitflow_exercise()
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
