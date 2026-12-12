#!/usr/bin/env python3
"""Verify fork-sync behavior: fetch+rebase vs. pull --no-ff when main is behind upstream/main."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

AUTHOR_NAME = "Course Student"
AUTHOR_EMAIL = "student@example.invalid"
EXPECTED_AUTHOR = f"{AUTHOR_NAME} <{AUTHOR_EMAIL}>"


def run_git(
    args: list[str],
    cwd: Path,
    env: dict[str, str],
) -> subprocess.CompletedProcess[str]:
    """Run a Git command strictly with check=True and UTF-8 output capture."""
    return subprocess.run(
        ["git", *args],
        cwd=cwd,
        env=env,
        text=True,
        encoding="utf-8",
        capture_output=True,
        check=True,
    )


def build_isolated_env(home_dir: Path) -> dict[str, str]:
    """Return an isolated environment unaffected by user/system Git configs."""
    env = {
        key: value
        for key, value in os.environ.items()
        if not key.startswith("GIT_AUTHOR_")
        and not key.startswith("GIT_COMMITTER_")
        and not key.startswith("GIT_CONFIG")
        and key not in {"GIT_EDITOR", "GIT_SEQUENCE_EDITOR", "GIT_MERGE_AUTOEDIT"}
    }
    env["HOME"] = str(home_dir)
    env["GIT_CONFIG_GLOBAL"] = str(home_dir / ".gitconfig")
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    env["GIT_TERMINAL_PROMPT"] = "0"
    env["LC_ALL"] = "C"
    return env


def git_rev_parse(repo: Path, env: dict[str, str], *args: str) -> str:
    """Return trimmed stdout from `git rev-parse`."""
    return run_git(["rev-parse", *args], repo, env).stdout.strip()


def configure_repo(repo: Path, env: dict[str, str]) -> None:
    """Configure deterministic local author identity and disable commit signing."""
    run_git(["config", "user.name", AUTHOR_NAME], repo, env)
    run_git(["config", "user.email", AUTHOR_EMAIL], repo, env)
    run_git(["config", "commit.gpgsign", "false"], repo, env)


def prepare_local_repo(
    seed_repo: Path,
    target_repo: Path,
    env: dict[str, str],
    expected_b: str,
) -> None:
    """Clone seed at Commit B, strip origin, and check out topic at Commit B."""
    run_git(["clone", seed_repo.resolve().as_uri(), str(target_repo)], seed_repo.parent, env)
    run_git(["remote", "remove", "origin"], target_repo, env)
    configure_repo(target_repo, env)
    run_git(["checkout", "-b", "topic"], target_repo, env)

    assert git_rev_parse(target_repo, env, "refs/heads/main") == expected_b
    assert git_rev_parse(target_repo, env, "refs/heads/topic") == expected_b
    assert git_rev_parse(target_repo, env, "HEAD") == expected_b
    assert run_git(["symbolic-ref", "HEAD"], target_repo, env).stdout.strip() == "refs/heads/topic"


def run_guide_setup_anchors(
    repo: Path,
    upstream_url: str,
    env: dict[str, str],
    expected_b: str,
) -> dict[str, str]:
    """Run git status, git checkout main, and git remote add upstream and assert state."""
    status_before = run_git(["status"], repo, env).stdout
    assert "On branch topic" in status_before, f"Expected topic branch in status:\n{status_before}"
    assert "nothing to commit, working tree clean" in status_before, (
        f"Expected clean working tree in status:\n{status_before}"
    )
    assert run_git(["status", "--porcelain"], repo, env).stdout == ""

    run_git(["checkout", "main"], repo, env)
    head_sym_after_checkout = run_git(["symbolic-ref", "HEAD"], repo, env).stdout.strip()
    head_sha_after_checkout = git_rev_parse(repo, env, "HEAD")
    assert head_sym_after_checkout == "refs/heads/main", (
        f"Expected HEAD at refs/heads/main, got {head_sym_after_checkout!r}"
    )
    assert head_sha_after_checkout == expected_b, (
        f"Expected HEAD at Commit B ({expected_b}), got {head_sha_after_checkout}"
    )

    run_git(["remote", "add", "upstream", upstream_url], repo, env)
    configured_url = run_git(["remote", "get-url", "upstream"], repo, env).stdout.strip()
    assert configured_url == upstream_url, (
        f"Expected upstream URL {upstream_url!r}, got {configured_url!r}"
    )
    return {
        "status_before": status_before.strip(),
        "head_symbolic_after_checkout": head_sym_after_checkout,
        "head_commit_after_checkout": head_sha_after_checkout,
        "upstream_url": configured_url,
    }


def capture_post_sync_state(repo: Path, env: dict[str, str]) -> dict[str, object]:
    """Capture refs, commit parents, tree, status, tracked files, and log after sync."""
    parents_tokens = run_git(["rev-list", "--parents", "-n", "1", "main"], repo, env).stdout.split()
    main_commit = parents_tokens[0]
    parents = parents_tokens[1:]
    ahead_behind = run_git(
        ["rev-list", "--left-right", "--count", "upstream/main...main"],
        repo,
        env,
    ).stdout.rstrip("\n")
    return {
        "head_symbolic": run_git(["symbolic-ref", "HEAD"], repo, env).stdout.strip(),
        "head_commit": git_rev_parse(repo, env, "HEAD"),
        "refs_heads_main": git_rev_parse(repo, env, "refs/heads/main"),
        "refs_remotes_upstream_main": git_rev_parse(repo, env, "refs/remotes/upstream/main"),
        "refs_heads_topic": git_rev_parse(repo, env, "refs/heads/topic"),
        "main_commit": main_commit,
        "main_parents": parents,
        "main_tree": git_rev_parse(repo, env, "main^{tree}"),
        "upstream_main_tree": git_rev_parse(repo, env, "upstream/main^{tree}"),
        "ahead_behind_upstream_to_main": ahead_behind,
        "rev_list_main": run_git(["rev-list", "main"], repo, env).stdout.splitlines(),
        "status_porcelain": run_git(["status", "--porcelain"], repo, env).stdout,
        "status_short": run_git(["status", "--short"], repo, env).stdout,
        "diff_cached_name_status": run_git(["diff", "--cached", "--name-status"], repo, env).stdout,
        "diff_worktree_name_status": run_git(["diff", "--name-status"], repo, env).stdout,
        "ls_files": run_git(["ls-files"], repo, env).stdout.splitlines(),
        "notes_txt": (repo / "notes.txt").read_text(encoding="utf-8"),
        "todo_txt": (repo / "todo.txt").read_text(encoding="utf-8"),
        "main_author": run_git(["log", "-1", "--format=%an <%ae>", "main"], repo, env).stdout.strip(),
        "log_graph": run_git(
            ["log", "--oneline", "--graph", "--decorate", "--all"],
            repo,
            env,
        ).stdout.rstrip("\n"),
    }


def verify_workflows() -> dict[str, object]:
    """Run the full fork-sync comparison scenario and assert all expected states."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_path = Path(tmp_dir)
        home_dir = tmp_path / "home"
        home_dir.mkdir()
        env = build_isolated_env(home_dir)

        upstream_bare = tmp_path / "upstream.git"
        seed_repo = tmp_path / "seed"
        repo_rebase = tmp_path / "repo_rebase"
        repo_pull_merge = tmp_path / "repo_pull_merge"

        # 1. Build seed history up to Commit B and initialize both local repos at B.
        run_git(["init", "--bare", "-b", "main", str(upstream_bare)], tmp_path, env)
        run_git(["init", "-b", "main", str(seed_repo)], tmp_path, env)
        configure_repo(seed_repo, env)

        notes_seed = seed_repo / "notes.txt"
        notes_seed.write_text("alpha\n", encoding="utf-8")
        run_git(["add", "notes.txt"], seed_repo, env)
        run_git(["commit", "-m", "Commit A: add notes.txt"], seed_repo, env)
        commit_a = git_rev_parse(seed_repo, env, "HEAD")

        with notes_seed.open("a", encoding="utf-8") as handle:
            handle.write("beta\n")
        run_git(["add", "notes.txt"], seed_repo, env)
        run_git(["commit", "-m", "Commit B: append beta to notes.txt"], seed_repo, env)
        commit_b = git_rev_parse(seed_repo, env, "HEAD")

        prepare_local_repo(seed_repo, repo_rebase, env, commit_b)
        prepare_local_repo(seed_repo, repo_pull_merge, env, commit_b)

        # 2. Advance seed to Commit C and push A -> B -> C to bare upstream.git.
        todo_seed = seed_repo / "todo.txt"
        todo_seed.write_text("one\n", encoding="utf-8")
        run_git(["add", "todo.txt"], seed_repo, env)
        run_git(["commit", "-m", "Commit C: add todo.txt"], seed_repo, env)
        commit_c = git_rev_parse(seed_repo, env, "HEAD")
        tree_c = git_rev_parse(seed_repo, env, "HEAD^{tree}")

        upstream_url = upstream_bare.resolve().as_uri()
        assert upstream_url.startswith("file://"), f"Expected file:// URL, got {upstream_url!r}"
        run_git(["push", upstream_url, "main"], seed_repo, env)

        assert git_rev_parse(upstream_bare, env, "refs/heads/main") == commit_c
        upstream_history = run_git(["rev-list", "--reverse", "main"], upstream_bare, env).stdout.splitlines()
        assert upstream_history == [commit_a, commit_b, commit_c]
        authors = run_git(["log", "--format=%an <%ae>", "main"], upstream_bare, env).stdout.splitlines()
        assert authors == [EXPECTED_AUTHOR, EXPECTED_AUTHOR, EXPECTED_AUTHOR]

        # 3. Run the guide's setup anchors in both repos.
        rebase_setup = run_guide_setup_anchors(repo_rebase, upstream_url, env, commit_b)
        pull_setup = run_guide_setup_anchors(repo_pull_merge, upstream_url, env, commit_b)

        # 4. Run Workflow 1 (fetch + rebase) in repo_rebase.
        run_git(["fetch", "upstream"], repo_rebase, env)
        assert git_rev_parse(repo_rebase, env, "refs/remotes/upstream/main") == commit_c
        run_git(["rebase", "upstream/main"], repo_rebase, env)

        # 5. Run Workflow 2 (pull --no-ff --no-edit) in repo_pull_merge.
        run_git(["pull", "--no-ff", "--no-edit", "upstream", "main"], repo_pull_merge, env)

        rebase_state = capture_post_sync_state(repo_rebase, env)
        pull_state = capture_post_sync_state(repo_pull_merge, env)
        commit_m = str(pull_state["refs_heads_main"])

        # 6. Assert all meaningful state facts across both workflows.
        # 6.1 Ref/Commit difference
        assert rebase_state["head_symbolic"] == "refs/heads/main"
        assert rebase_state["head_commit"] == commit_c
        assert rebase_state["refs_heads_main"] == commit_c
        assert rebase_state["refs_remotes_upstream_main"] == commit_c
        assert rebase_state["main_parents"] == [commit_b], (
            f"Expected 1 parent [{commit_b}] in repo_rebase, got {rebase_state['main_parents']}"
        )
        assert rebase_state["rev_list_main"] == [commit_c, commit_b, commit_a]

        assert pull_state["head_symbolic"] == "refs/heads/main"
        assert pull_state["head_commit"] == commit_m
        assert commit_m not in {commit_a, commit_b, commit_c}, (
            f"Expected new merge commit M != C, got {commit_m}"
        )
        assert pull_state["refs_remotes_upstream_main"] == commit_c
        assert pull_state["main_parents"] == [commit_b, commit_c], (
            f"Expected 2 parents [{commit_b}, {commit_c}] in repo_pull_merge, got {pull_state['main_parents']}"
        )
        assert pull_state["main_author"] == EXPECTED_AUTHOR

        # 6.2 Ahead/behind difference
        assert rebase_state["ahead_behind_upstream_to_main"] == "0\t0", (
            f"Expected '0\\t0' in repo_rebase, got {rebase_state['ahead_behind_upstream_to_main']!r}"
        )
        assert pull_state["ahead_behind_upstream_to_main"] == "0\t1", (
            f"Expected '0\\t1' in repo_pull_merge, got {pull_state['ahead_behind_upstream_to_main']!r}"
        )

        # 6.3 Tree, index, worktree, file content, and unrelated ref equivalence
        for name, state in (("repo_rebase", rebase_state), ("repo_pull_merge", pull_state)):
            assert state["main_tree"] == tree_c, (
                f"Expected {name} main^{{tree}} == {tree_c}, got {state['main_tree']}"
            )
            assert state["upstream_main_tree"] == tree_c
            assert state["notes_txt"] == "alpha\nbeta\n", (
                f"Unexpected notes.txt in {name}: {state['notes_txt']!r}"
            )
            assert state["todo_txt"] == "one\n", (
                f"Unexpected todo.txt in {name}: {state['todo_txt']!r}"
            )
            assert state["ls_files"] == ["notes.txt", "todo.txt"], (
                f"Unexpected tracked files in {name}: {state['ls_files']!r}"
            )
            assert state["status_porcelain"] == "", (
                f"Expected clean git status --porcelain in {name}, got {state['status_porcelain']!r}"
            )
            assert state["diff_cached_name_status"] == "", (
                f"Expected clean index in {name}, got {state['diff_cached_name_status']!r}"
            )
            assert state["diff_worktree_name_status"] == "", (
                f"Expected clean worktree in {name}, got {state['diff_worktree_name_status']!r}"
            )
            assert state["refs_heads_topic"] == commit_b, (
                f"Expected refs/heads/topic unchanged at {commit_b} in {name}, got {state['refs_heads_topic']}"
            )

        git_version = run_git(["--version"], tmp_path, env).stdout.strip()
        python_version = f"Python {sys.version.split()[0]}"

        assertions = [
            {
                "id": "setup_anchors_both_repos",
                "description": "Guide setup anchors (`git status`, `git checkout main`, `git remote add upstream`) in both repos",
                "expected": {
                    "initial_branch": "topic (clean)",
                    "post_checkout_head": f"refs/heads/main @ {commit_b}",
                    "upstream_url": upstream_url,
                },
                "actual": {
                    "repo_rebase": rebase_setup,
                    "repo_pull_merge": pull_setup,
                },
                "status": "PASS",
            },
            {
                "id": "ref_commit_rebase",
                "description": "repo_rebase `refs/heads/main == C == refs/remotes/upstream/main` with 1 parent B",
                "expected": {
                    "refs_heads_main": commit_c,
                    "refs_remotes_upstream_main": commit_c,
                    "main_parents": [commit_b],
                },
                "actual": {
                    "refs_heads_main": rebase_state["refs_heads_main"],
                    "refs_remotes_upstream_main": rebase_state["refs_remotes_upstream_main"],
                    "main_parents": rebase_state["main_parents"],
                },
                "status": "PASS",
            },
            {
                "id": "ref_commit_pull_merge",
                "description": "repo_pull_merge `refs/heads/main == M != C` with 2 parents B and C",
                "expected": {
                    "refs_heads_main_not_equal_C": f"!= {commit_c}",
                    "refs_remotes_upstream_main": commit_c,
                    "main_parents": [commit_b, commit_c],
                },
                "actual": {
                    "refs_heads_main": commit_m,
                    "refs_remotes_upstream_main": pull_state["refs_remotes_upstream_main"],
                    "main_parents": pull_state["main_parents"],
                },
                "status": "PASS",
            },
            {
                "id": "ahead_behind_count",
                "description": "`git rev-list --left-right --count upstream/main...main` is `0\\t0` vs `0\\t1`",
                "expected": {
                    "repo_rebase": "0\t0",
                    "repo_pull_merge": "0\t1",
                },
                "actual": {
                    "repo_rebase": rebase_state["ahead_behind_upstream_to_main"],
                    "repo_pull_merge": pull_state["ahead_behind_upstream_to_main"],
                },
                "status": "PASS",
            },
            {
                "id": "tree_worktree_index_topic_equivalence",
                "description": "Identical `main^{tree} == C^{tree}`, file contents, clean status/index, and unchanged `topic` at B",
                "expected": {
                    "main_tree": tree_c,
                    "notes_txt": "alpha\nbeta\n",
                    "todo_txt": "one\n",
                    "status_porcelain": "",
                    "refs_heads_topic": commit_b,
                },
                "actual": {
                    "repo_rebase": {
                        "main_tree": rebase_state["main_tree"],
                        "notes_txt": rebase_state["notes_txt"],
                        "todo_txt": rebase_state["todo_txt"],
                        "status_porcelain": rebase_state["status_porcelain"],
                        "refs_heads_topic": rebase_state["refs_heads_topic"],
                    },
                    "repo_pull_merge": {
                        "main_tree": pull_state["main_tree"],
                        "notes_txt": pull_state["notes_txt"],
                        "todo_txt": pull_state["todo_txt"],
                        "status_porcelain": pull_state["status_porcelain"],
                        "refs_heads_topic": pull_state["refs_heads_topic"],
                    },
                },
                "status": "PASS",
            },
        ]

        return {
            "task": "R03-T006",
            "status": "PASS",
            "tool_versions": {
                "git": git_version,
                "python3": python_version,
            },
            "inputs": {
                "author": EXPECTED_AUTHOR,
                "upstream_url": upstream_url,
                "commits": {
                    "A": commit_a,
                    "B": commit_b,
                    "C": commit_c,
                    "M": commit_m,
                },
                "tree_c": tree_c,
                "initial_state": "main at B, topic at B, HEAD on topic; upstream/main at C (A -> B -> C)",
                "workflows": {
                    "repo_rebase": ["git fetch upstream", "git rebase upstream/main"],
                    "repo_pull_merge": ["git pull --no-ff --no-edit upstream main"],
                },
            },
            "assertions": assertions,
            "repos": {
                "repo_rebase": {
                    "setup": rebase_setup,
                    "post_sync": rebase_state,
                },
                "repo_pull_merge": {
                    "setup": pull_setup,
                    "post_sync": pull_state,
                },
            },
        }


def print_summary(report: dict[str, object]) -> None:
    """Print a concise human-readable verification summary to stdout."""
    versions = report["tool_versions"]
    inputs = report["inputs"]
    commits = inputs["commits"]
    repos = report["repos"]
    rebase_post = repos["repo_rebase"]["post_sync"]
    pull_post = repos["repo_pull_merge"]["post_sync"]

    print("=== R03-T006 Fork Sync Workflow Comparison Summary ===")
    print(f"Tool versions : {versions['git']} | {versions['python3']}")
    print(f"Author        : {inputs['author']}")
    print(f"Upstream URL  : {inputs['upstream_url']}")
    print("Dynamic object IDs (via git rev-parse):")
    print(f"  - Commit A        : {commits['A']}")
    print(f"  - Commit B        : {commits['B']}")
    print(f"  - Commit C        : {commits['C']}")
    print(f"  - Merge Commit M  : {commits['M']}")
    print(f"  - Tree C^{{tree}}   : {inputs['tree_c']}")
    print("Expected vs. Actual:")
    for item in report["assertions"]:
        print(f"  [{item['status']}] {item['id']}: {item['description']}")
    print(
        f"  - repo_rebase     : main={rebase_post['refs_heads_main']} "
        f"parents={rebase_post['main_parents']} "
        f"ahead_behind={rebase_post['ahead_behind_upstream_to_main']!r} "
        f"tree={rebase_post['main_tree']} topic={rebase_post['refs_heads_topic']} "
        f"porcelain={rebase_post['status_porcelain']!r}"
    )
    print(
        f"  - repo_pull_merge : main={pull_post['refs_heads_main']} "
        f"parents={pull_post['main_parents']} "
        f"ahead_behind={pull_post['ahead_behind_upstream_to_main']!r} "
        f"tree={pull_post['main_tree']} topic={pull_post['refs_heads_topic']} "
        f"porcelain={pull_post['status_porcelain']!r}"
    )
    print("Log (repo_rebase):")
    for line in str(rebase_post["log_graph"]).splitlines():
        print(f"  {line}")
    print("Log (repo_pull_merge):")
    for line in str(pull_post["log_graph"]).splitlines():
        print(f"  {line}")
    print("RESULT: PASS (all assertions succeeded)")


def parse_args(argv: list[str]) -> argparse.Namespace:
    """Parse optional CLI flags."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--results-json",
        type=Path,
        default=None,
        help="Optional output path to write structured JSON verification results.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    try:
        report = verify_workflows()
    except (AssertionError, subprocess.CalledProcessError) as exc:
        print(f"RESULT: FAIL ({exc})", file=sys.stderr)
        if isinstance(exc, subprocess.CalledProcessError):
            if exc.stdout:
                print(f"stdout:\n{exc.stdout}", file=sys.stderr)
            if exc.stderr:
                print(f"stderr:\n{exc.stderr}", file=sys.stderr)
        return 1

    if args.results_json is not None:
        args.results_json.parent.mkdir(parents=True, exist_ok=True)
        args.results_json.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    print_summary(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
