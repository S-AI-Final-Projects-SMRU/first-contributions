#!/usr/bin/env python3
"""Verify `keeping-your-fork-synced-with-this-repository.md` prerequisites and sync flow."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
DOC_PATH = (
    REPO_ROOT
    / "docs/additional-material/git_workflow_scenarios/keeping-your-fork-synced-with-this-repository.md"
)
AUTHOR_NAME = "Course Student"
AUTHOR_EMAIL = "student@example.invalid"
AUTHOR_IDENTITY = f"{AUTHOR_NAME} <{AUTHOR_EMAIL}>"


def snapshot_real_global_gitconfig() -> dict[str, Any]:
    """Capture existence and SHA-256 of the real `~/.gitconfig` before isolation."""
    gitconfig_path = Path.home() / ".gitconfig"
    if gitconfig_path.exists():
        digest = hashlib.sha256(gitconfig_path.read_bytes()).hexdigest()
        return {"path": str(gitconfig_path), "exists": True, "sha256": digest}
    return {"path": str(gitconfig_path), "exists": False, "sha256": None}


def build_isolated_env(home_dir: Path) -> dict[str, str]:
    """Return an isolated environment so host global/system Git configs are untouched."""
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
    env["GIT_CONFIG_GLOBAL"] = os.devnull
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
    """Run a Git command with UTF-8 output capture."""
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


def status_porcelain(repo: Path, env: dict[str, str]) -> str:
    """Return `git status --porcelain` without stripping leading status columns."""
    return run_git(["status", "--porcelain"], repo, env).stdout.rstrip("\n")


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


def record_check(
    checks: list[dict[str, Any]],
    category: str,
    name: str,
    expected: Any,
    actual: Any,
) -> None:
    """Assert expected == actual and record a structured check entry."""
    assert actual == expected, f"[{category}] {name}: expected {expected!r}, got {actual!r}"
    checks.append(
        {
            "category": category,
            "name": name,
            "expected": expected,
            "actual": actual,
            "passed": True,
        }
    )


def verify_doc_integrity() -> dict[str, Any]:
    """Validate that original guide elements and new precondition sections are present."""
    assert DOC_PATH.is_file(), f"Missing documentation file: {DOC_PATH}"
    text = DOC_PATH.read_text(encoding="utf-8")

    required_anchors = [
        "# Keeping your fork synced with this repository",
        '<img style="float;" src="https://firstcontributions.github.io/assets/additional-material/triangle_workflow.png" alt="triangle workflow" />',
        "git status",
        "git checkout main",
        "git remote add upstream https://github.com/firstcontributions/first-contributions.git",
        "git fetch upstream",
        "git rebase upstream/main",
        "git push origin main",
        "## Precondition Checklist",
        "git rev-parse --is-inside-work-tree",
        "git status --porcelain",
        "git diff --cached --name-only",
        "git config --local",
        "### Minimal Setup Example",
        'git config --local user.name "Course Student"',
        'git config --local user.email "student@example.invalid"',
    ]
    missing = [anchor for anchor in required_anchors if anchor not in text]
    assert not missing, f"Documentation missing required anchors: {missing}"

    return {
        "doc_path": DOC_PATH.relative_to(REPO_ROOT).as_posix(),
        "anchors_checked": required_anchors,
        "missing_anchors": missing,
    }


def verify_fork_sync_workflow() -> dict[str, Any]:
    """Run all prerequisite checks, sync steps, state assertions, and global config checks."""
    gitconfig_before = snapshot_real_global_gitconfig()

    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_path = Path(tmp_dir)
        home_dir = tmp_path / "home"
        home_dir.mkdir()
        env = build_isolated_env(home_dir)

        git_version = run_git(["--version"], tmp_path, env).stdout.strip()
        python_version = f"Python {sys.version.split()[0]}"

        upstream_repo = tmp_path / "upstream.git"
        origin_repo = tmp_path / "origin.git"
        seed_repo = tmp_path / "seed"
        local_repo = tmp_path / "local"
        upstream_repo.mkdir()
        origin_repo.mkdir()
        seed_repo.mkdir()

        upstream_url = upstream_repo.as_uri()
        origin_url = origin_repo.as_uri()

        # Build bare upstream.git (A -> B -> C) and bare origin.git (main=B, topic=B).
        run_git(["init", "--bare", "-b", "main"], upstream_repo, env)
        run_git(["init", "--bare", "-b", "main"], origin_repo, env)

        run_git(["init", "-b", "main"], seed_repo, env)
        run_git(["config", "--local", "user.name", AUTHOR_NAME], seed_repo, env)
        run_git(["config", "--local", "user.email", AUTHOR_EMAIL], seed_repo, env)
        run_git(["config", "--local", "commit.gpgsign", "false"], seed_repo, env)

        notes_path = seed_repo / "notes.txt"
        notes_path.write_text("alpha\n", encoding="utf-8")
        run_git(["add", "notes.txt"], seed_repo, env)
        run_git(["commit", "-m", "Commit A: create notes.txt"], seed_repo, env)
        commit_a = rev_parse(seed_repo, env, "HEAD")

        with notes_path.open("a", encoding="utf-8") as handle:
            handle.write("beta\n")
        run_git(["add", "notes.txt"], seed_repo, env)
        run_git(["commit", "-m", "Commit B: append beta to notes.txt"], seed_repo, env)
        commit_b = rev_parse(seed_repo, env, "HEAD")
        run_git(["branch", "topic", commit_b], seed_repo, env)

        todo_path = seed_repo / "todo.txt"
        todo_path.write_text("one\n", encoding="utf-8")
        run_git(["add", "todo.txt"], seed_repo, env)
        run_git(["commit", "-m", "Commit C: add todo.txt"], seed_repo, env)
        commit_c = rev_parse(seed_repo, env, "HEAD")

        for label, cid in (("A", commit_a), ("B", commit_b), ("C", commit_c)):
            author = run_git(["show", "-s", "--format=%an <%ae>", cid], seed_repo, env).stdout.strip()
            assert author == AUTHOR_IDENTITY, (
                f"Expected author {AUTHOR_IDENTITY!r} on Commit {label}, got {author!r}"
            )

        run_git(["push", upstream_url, "refs/heads/main:refs/heads/main"], seed_repo, env)
        run_git(
            ["push", origin_url, f"{commit_b}:refs/heads/main", f"{commit_b}:refs/heads/topic"],
            seed_repo,
            env,
        )

        # Create local working repo cloned from origin.git, with main=B, topic=B, HEAD on topic.
        run_git(["clone", origin_url, str(local_repo)], tmp_path, env)
        run_git(["checkout", "--track", "origin/topic"], local_repo, env)
        run_git(["config", "--local", "user.name", AUTHOR_NAME], local_repo, env)
        run_git(["config", "--local", "user.email", AUTHOR_EMAIL], local_repo, env)
        run_git(["config", "--local", "commit.gpgsign", "false"], local_repo, env)

        checks: list[dict[str, Any]] = []

        # --- Prerequisite 1: Repository & remote state ---
        inside_wt = run_git(["rev-parse", "--is-inside-work-tree"], local_repo, env).stdout.strip()
        origin_get_url = run_git(["remote", "get-url", "origin"], local_repo, env).stdout.strip()
        upstream_missing_res = run_git(["remote", "get-url", "upstream"], local_repo, env, check=False)

        record_check(checks, "prereq_repo_remote", "is_inside_work_tree", "true", inside_wt)
        record_check(checks, "prereq_repo_remote", "origin_url", origin_url, origin_get_url)
        record_check(
            checks,
            "prereq_repo_remote",
            "upstream_absent_nonzero",
            True,
            upstream_missing_res.returncode != 0,
        )

        # --- Prerequisite 2: Local config & global isolation ---
        local_name = run_git(["config", "--local", "user.name"], local_repo, env).stdout.strip()
        local_email = run_git(["config", "--local", "user.email"], local_repo, env).stdout.strip()
        global_list = run_git(["config", "--list", "--global"], local_repo, env).stdout.strip()

        record_check(checks, "prereq_local_config", "local_user_name", AUTHOR_NAME, local_name)
        record_check(checks, "prereq_local_config", "local_user_email", AUTHOR_EMAIL, local_email)
        record_check(checks, "prereq_local_config", "isolated_global_config_empty", "", global_list)

        # --- Prerequisite 3: Branch & staged/worktree state (+ dirty-index probe) ---
        status_out = run_git(["status"], local_repo, env).stdout
        first_status_line = status_out.splitlines()[0] if status_out.splitlines() else ""
        cached_clean = run_git(["diff", "--cached", "--name-only"], local_repo, env).stdout.strip()
        porcelain_clean = status_porcelain(local_repo, env)

        record_check(checks, "prereq_branch_worktree", "initial_status_branch", "On branch topic", first_status_line)
        record_check(checks, "prereq_branch_worktree", "initial_head_symbolic_ref", "refs/heads/topic", symbolic_ref(local_repo, env))
        record_check(checks, "prereq_branch_worktree", "initial_main_oid", commit_b, rev_parse(local_repo, env, "refs/heads/main"))
        record_check(checks, "prereq_branch_worktree", "initial_topic_oid", commit_b, rev_parse(local_repo, env, "refs/heads/topic"))
        record_check(checks, "prereq_branch_worktree", "diff_cached_clean", "", cached_clean)
        record_check(checks, "prereq_branch_worktree", "status_porcelain_clean", "", porcelain_clean)

        # Probe: verify staged-change check detects a dirty index, then restore clean state.
        probe_file = local_repo / "dirty_probe.txt"
        probe_file.write_text("temporary staged probe\n", encoding="utf-8")
        run_git(["add", "dirty_probe.txt"], local_repo, env)
        cached_dirty = run_git(["diff", "--cached", "--name-only"], local_repo, env).stdout.strip()
        porcelain_dirty = status_porcelain(local_repo, env)
        run_git(["reset", "--", "dirty_probe.txt"], local_repo, env)
        probe_file.unlink()
        cached_restored = run_git(["diff", "--cached", "--name-only"], local_repo, env).stdout.strip()
        porcelain_restored = status_porcelain(local_repo, env)

        record_check(checks, "prereq_dirty_index_probe", "staged_probe_detected", "dirty_probe.txt", cached_dirty)
        record_check(checks, "prereq_dirty_index_probe", "porcelain_probe_detected", "A  dirty_probe.txt", porcelain_dirty)
        record_check(checks, "prereq_dirty_index_probe", "restored_cached_clean", "", cached_restored)
        record_check(checks, "prereq_dirty_index_probe", "restored_porcelain_clean", "", porcelain_restored)

        # --- Step 4: Execute guide commands & verify resulting state ---
        run_git(["checkout", "main"], local_repo, env)
        record_check(checks, "sync_step_1_checkout", "head_symbolic_ref", "refs/heads/main", symbolic_ref(local_repo, env))
        record_check(checks, "sync_step_1_checkout", "head_oid_at_B", commit_b, rev_parse(local_repo, env, "HEAD"))

        run_git(["remote", "add", "upstream", upstream_url], local_repo, env)
        upstream_get_url = run_git(["remote", "get-url", "upstream"], local_repo, env).stdout.strip()
        record_check(checks, "sync_step_2_add_upstream", "upstream_url", upstream_url, upstream_get_url)

        run_git(["fetch", "upstream"], local_repo, env)
        upstream_tracking = rev_parse(local_repo, env, "refs/remotes/upstream/main")
        record_check(checks, "sync_step_3_fetch", "refs_remotes_upstream_main", commit_c, upstream_tracking)

        run_git(["rebase", "upstream/main"], local_repo, env)
        local_main_after = rev_parse(local_repo, env, "refs/heads/main")
        local_topic_after = rev_parse(local_repo, env, "refs/heads/topic")
        notes_after = (local_repo / "notes.txt").read_text(encoding="utf-8")
        todo_after = (local_repo / "todo.txt").read_text(encoding="utf-8")
        porcelain_after_rebase = status_porcelain(local_repo, env)

        record_check(checks, "sync_step_4_rebase", "refs_heads_main", commit_c, local_main_after)
        record_check(checks, "sync_step_4_rebase", "notes_txt", "alpha\nbeta\n", notes_after)
        record_check(checks, "sync_step_4_rebase", "todo_txt", "one\n", todo_after)
        record_check(checks, "sync_step_4_rebase", "refs_heads_topic_untouched", commit_b, local_topic_after)
        record_check(checks, "sync_step_4_rebase", "status_porcelain", "", porcelain_after_rebase)

        run_git(["push", "origin", "main"], local_repo, env)
        origin_bare_main = rev_parse(origin_repo, env, "refs/heads/main")
        origin_bare_topic = rev_parse(origin_repo, env, "refs/heads/topic")
        origin_tracking_main = rev_parse(local_repo, env, "refs/remotes/origin/main")

        record_check(checks, "sync_step_5_push_origin", "origin_bare_main", commit_c, origin_bare_main)
        record_check(checks, "sync_step_5_push_origin", "origin_bare_topic_untouched", commit_b, origin_bare_topic)
        record_check(checks, "sync_step_5_push_origin", "refs_remotes_origin_main", commit_c, origin_tracking_main)

        final_local_refs = show_refs(local_repo, env)
        final_origin_refs = show_refs(origin_repo, env)
        final_upstream_refs = show_refs(upstream_repo, env)

    # --- Step 5: Verify global ~/.gitconfig untouched & documentation integrity ---
    gitconfig_after = snapshot_real_global_gitconfig()
    record_check(checks, "global_config_integrity", "gitconfig_exists_unchanged", gitconfig_before["exists"], gitconfig_after["exists"])
    record_check(checks, "global_config_integrity", "gitconfig_sha256_unchanged", gitconfig_before["sha256"], gitconfig_after["sha256"])

    doc_check = verify_doc_integrity()
    record_check(checks, "doc_integrity", "missing_anchors", [], doc_check["missing_anchors"])

    return {
        "task": "R03-T009",
        "status": "PASS",
        "tool_versions": {
            "git": git_version,
            "python": python_version,
        },
        "inputs": {
            "author": AUTHOR_IDENTITY,
            "isolated_git_config": {
                "GIT_CONFIG_NOSYSTEM": "1",
                "GIT_CONFIG_SYSTEM": os.devnull,
                "GIT_CONFIG_GLOBAL": os.devnull,
                "local_user_name": AUTHOR_NAME,
                "local_user_email": AUTHOR_EMAIL,
            },
            "remotes": {
                "origin": "bare local fork via file:// URL (initialized with main=B, topic=B)",
                "upstream": "bare local upstream via file:// URL (initialized with main=C, added during sync)",
            },
            "commits": {
                "A": {"oid": commit_a, "summary": "creates notes.txt with 'alpha\\n'"},
                "B": {"oid": commit_b, "summary": "appends 'beta\\n' to notes.txt; origin main & topic start at B"},
                "C": {"oid": commit_c, "summary": "adds todo.txt with 'one\\n' on upstream/main"},
            },
        },
        "global_gitconfig_proof": {
            "before": gitconfig_before,
            "after": gitconfig_after,
            "untouched": gitconfig_before == gitconfig_after,
        },
        "checks": checks,
        "final_refs": {
            "local": final_local_refs,
            "origin_bare": final_origin_refs,
            "upstream_bare": final_upstream_refs,
        },
        "doc_validation": doc_check,
    }


def print_summary(report: dict[str, Any]) -> None:
    """Print a concise human-readable verification summary."""
    tools = report["tool_versions"]
    commits = report["inputs"]["commits"]
    gc_proof = report["global_gitconfig_proof"]
    print("=== R03-T009 Fork Sync Prerequisites Verification Summary ===")
    print(f"Tool versions  : {tools['git']} | {tools['python']}")
    print(f"Author (local) : {report['inputs']['author']}")
    print("Captured dynamic object IDs:")
    print(f"  - Commit A        : {commits['A']['oid']}")
    print(f"  - Commit B (init) : {commits['B']['oid']}")
    print(f"  - Commit C (upstr): {commits['C']['oid']}")
    print(
        f"Global config  : {gc_proof['before']['path']} "
        f"(exists={gc_proof['after']['exists']}, untouched={gc_proof['untouched']})"
    )
    print(
        f"Doc anchors    : {len(report['doc_validation']['anchors_checked'])} verified, "
        f"missing={len(report['doc_validation']['missing_anchors'])}"
    )
    print(f"Checks passed  : {len(report['checks'])}/{len(report['checks'])}")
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
    """Execute checks and output summary."""
    args = parse_args(argv)
    try:
        report = verify_fork_sync_workflow()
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
