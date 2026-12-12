#!/usr/bin/env python3
"""Verify `moving-a-commit-to-a-different-branch.md` failure and `-b` recovery."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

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
    """Return the full target ref of a symbolic ref."""
    return run_git(["symbolic-ref", ref], repo, env).stdout.strip()


def ref_exists(repo: Path, env: dict[str, str], ref: str) -> bool:
    """Return True if an exact Git ref exists, checking exit status explicitly."""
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
    """Return `git status --porcelain` output without stripping leading status codes."""
    return run_git(["status", "--porcelain"], repo, env).stdout.rstrip("\n")


def tree_entries(repo: Path, env: dict[str, str], rev: str) -> list[str]:
    """List tracked file paths in the tree for the given revision."""
    out = run_git(["ls-tree", "-r", "--name-only", rev], repo, env).stdout.strip()
    return out.splitlines() if out else []


def working_tree_files(repo: Path) -> list[str]:
    """Return sorted relative paths of files in the working tree excluding `.git`."""
    return sorted(
        path.relative_to(repo).as_posix()
        for path in repo.rglob("*")
        if path.is_file() and ".git" not in path.parts
    )


def capture_snapshot(repo: Path, env: dict[str, str]) -> dict[str, Any]:
    """Capture ref, tree, stash, and working-tree state at a workflow checkpoint."""
    refs = show_refs(repo, env)
    trees: dict[str, str] = {}
    for ref in refs:
        if ref.startswith("refs/heads/"):
            branch_name = ref.removeprefix("refs/heads/")
            trees[branch_name] = rev_parse(repo, env, f"{ref}^{{tree}}")

    stash_present = ref_exists(repo, env, "refs/stash")
    return {
        "head_symbolic_ref": symbolic_ref(repo, env, "HEAD"),
        "head_oid": rev_parse(repo, env, "HEAD"),
        "head_tree": rev_parse(repo, env, "HEAD^{tree}"),
        "refs": refs,
        "branch_trees": trees,
        "stash_exists": stash_present,
        "stash_oid": rev_parse(repo, env, "refs/stash") if stash_present else None,
        "status_porcelain": status_porcelain(repo, env),
        "working_tree_files": working_tree_files(repo),
    }


def record_check(
    checks: list[dict[str, Any]],
    step: str,
    name: str,
    expected: Any,
    actual: Any,
) -> None:
    """Assert expected == actual and append a structured check record."""
    assert actual == expected, f"[{step}] {name}: expected {expected!r}, got {actual!r}"
    checks.append(
        {
            "step": step,
            "name": name,
            "expected": expected,
            "actual": actual,
            "passed": True,
        }
    )


def verify_workflow() -> dict[str, Any]:
    """Run the temp-repo scenario for failing and repaired `git checkout` flows."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_path = Path(tmp_dir)
        home_dir = tmp_path / "home"
        home_dir.mkdir()
        (home_dir / ".gitconfig").write_text("", encoding="utf-8")
        repo = tmp_path / "repo"
        repo.mkdir()
        env = build_isolated_env(home_dir)

        git_version = run_git(["--version"], tmp_path, env).stdout.strip()
        python_version = f"Python {sys.version.split()[0]}"

        # Initialize isolated repository on branch main.
        run_git(["init", "-b", "main"], repo, env)
        run_git(["config", "--local", "user.name", AUTHOR_NAME], repo, env)
        run_git(["config", "--local", "user.email", AUTHOR_EMAIL], repo, env)
        run_git(["config", "--local", "commit.gpgsign", "false"], repo, env)

        global_cfg = run_git(["config", "--list", "--global"], repo, env, check=False)
        assert global_cfg.returncode == 0, (
            f"Expected empty isolated global Git config exit 0, got rc={global_cfg.returncode}: "
            f"{global_cfg.stderr!r}"
        )
        assert global_cfg.stdout.strip() == "", (
            f"Expected empty isolated global Git config, got: {global_cfg.stdout!r}"
        )

        # Commit A: creates notes.txt with "alpha\n"
        notes_path = repo / "notes.txt"
        notes_path.write_text("alpha\n", encoding="utf-8")
        run_git(["add", "notes.txt"], repo, env)
        run_git(["commit", "-m", "Commit A: create notes.txt"], repo, env)
        commit_a = rev_parse(repo, env, "HEAD")
        tree_a = rev_parse(repo, env, "HEAD^{tree}")

        # Commit B: appends "beta\n" to notes.txt; create branch topic at B
        with notes_path.open("a", encoding="utf-8") as handle:
            handle.write("beta\n")
        run_git(["add", "notes.txt"], repo, env)
        run_git(["commit", "-m", "Commit B: append beta to notes.txt"], repo, env)
        commit_b = rev_parse(repo, env, "HEAD")
        tree_b = rev_parse(repo, env, "HEAD^{tree}")
        run_git(["branch", "topic", commit_b], repo, env)

        # Commit C: adds todo.txt with "one\n" on main
        todo_path = repo / "todo.txt"
        todo_path.write_text("one\n", encoding="utf-8")
        run_git(["add", "todo.txt"], repo, env)
        run_git(["commit", "-m", "Commit C: add todo.txt"], repo, env)
        commit_c = rev_parse(repo, env, "HEAD")
        tree_c = rev_parse(repo, env, "HEAD^{tree}")

        for label, cid in (("A", commit_a), ("B", commit_b), ("C", commit_c)):
            author = run_git(["show", "-s", "--format=%an <%ae>", cid], repo, env).stdout.strip()
            assert author == AUTHOR_IDENTITY, (
                f"Expected author {AUTHOR_IDENTITY!r} on Commit {label}, got {author!r}"
            )

        assert symbolic_ref(repo, env, "HEAD") == "refs/heads/main", "HEAD must start on refs/heads/main"
        assert rev_parse(repo, env, "refs/heads/main") == commit_c, "main must start at Commit C"
        assert rev_parse(repo, env, "refs/heads/topic") == commit_b, "topic must start at Commit B"
        assert not ref_exists(repo, env, "refs/heads/feature"), "feature must not exist initially"
        assert not ref_exists(repo, env, "refs/stash"), "refs/stash must not exist initially"
        initial_snapshot = capture_snapshot(repo, env)

        checks: list[dict[str, Any]] = []

        # Step 1: git reset HEAD~ --soft
        res_reset = run_git(["reset", "HEAD~", "--soft"], repo, env)
        staged_names = run_git(["diff", "--cached", "--name-only"], repo, env).stdout.strip()
        todo_exists_after_reset = todo_path.exists()
        todo_text_after_reset = todo_path.read_text(encoding="utf-8") if todo_exists_after_reset else None
        after_reset_snapshot = capture_snapshot(repo, env)

        record_check(checks, "step_1_reset_soft", "exit_code", 0, res_reset.returncode)
        record_check(checks, "step_1_reset_soft", "head_symbolic_ref", "refs/heads/main", after_reset_snapshot["head_symbolic_ref"])
        record_check(checks, "step_1_reset_soft", "refs_heads_main_oid", commit_b, after_reset_snapshot["refs"]["refs/heads/main"])
        record_check(checks, "step_1_reset_soft", "diff_cached_name_only", "todo.txt", staged_names)
        record_check(checks, "step_1_reset_soft", "todo_txt_content", "one\n", todo_text_after_reset)
        record_check(checks, "step_1_reset_soft", "notes_txt_content", "alpha\nbeta\n", notes_path.read_text(encoding="utf-8"))

        # Step 2: git stash
        res_stash = run_git(["stash"], repo, env)
        after_stash_snapshot = capture_snapshot(repo, env)
        stash_oid = after_stash_snapshot["stash_oid"]

        record_check(checks, "step_2_stash", "exit_code", 0, res_stash.returncode)
        record_check(checks, "step_2_stash", "refs_stash_exists", True, after_stash_snapshot["stash_exists"])
        record_check(checks, "step_2_stash", "status_porcelain", "", after_stash_snapshot["status_porcelain"])
        record_check(checks, "step_2_stash", "todo_txt_in_working_tree", False, todo_path.exists())

        # Step 3: Bad case -> git checkout feature (when feature does not exist locally)
        res_bad = run_git(["checkout", "feature"], repo, env, check=False)
        after_bad_snapshot = capture_snapshot(repo, env)

        assert res_bad.returncode != 0, "Expected `git checkout feature` to exit non-zero"
        checks.append(
            {
                "step": "step_3_bad_checkout",
                "name": "exit_code_nonzero",
                "expected": "!= 0",
                "actual": res_bad.returncode,
                "passed": True,
            }
        )
        assert res_bad.stderr.strip() != "", "Expected non-empty stderr from failed `git checkout feature`"
        checks.append(
            {
                "step": "step_3_bad_checkout",
                "name": "stderr_non_empty",
                "expected": True,
                "actual": bool(res_bad.stderr.strip()),
                "passed": True,
            }
        )
        record_check(checks, "step_3_bad_checkout", "head_symbolic_ref", "refs/heads/main", after_bad_snapshot["head_symbolic_ref"])
        record_check(checks, "step_3_bad_checkout", "head_oid", commit_b, after_bad_snapshot["head_oid"])
        record_check(checks, "step_3_bad_checkout", "refs_heads_main_oid", commit_b, after_bad_snapshot["refs"]["refs/heads/main"])
        record_check(checks, "step_3_bad_checkout", "refs_heads_feature_exists", False, ref_exists(repo, env, "refs/heads/feature"))
        record_check(checks, "step_3_bad_checkout", "refs_stash_exists", True, after_bad_snapshot["stash_exists"])
        record_check(checks, "step_3_bad_checkout", "refs_stash_oid_preserved", stash_oid, after_bad_snapshot["stash_oid"])
        record_check(checks, "step_3_bad_checkout", "refs_heads_topic_oid", commit_b, after_bad_snapshot["refs"]["refs/heads/topic"])

        # Step 4: Repaired case -> git checkout -b feature, git stash pop, git add ., git commit
        repaired_cmds = [
            ["checkout", "-b", "feature"],
            ["stash", "pop"],
            ["add", "."],
            ["commit", "-m", "Move todo.txt to feature"],
        ]
        repaired_runs: list[dict[str, Any]] = []
        for cmd in repaired_cmds:
            proc = run_git(cmd, repo, env)
            repaired_runs.append(
                {
                    "command": f"git {' '.join(cmd)}",
                    "returncode": proc.returncode,
                    "stdout": proc.stdout.strip(),
                    "stderr": proc.stderr.strip(),
                }
            )
            record_check(checks, "step_4_repaired", f"exit_code:{' '.join(cmd)}", 0, proc.returncode)

        after_repair_snapshot = capture_snapshot(repo, env)
        feature_commit = after_repair_snapshot["refs"]["refs/heads/feature"]
        feature_parent = rev_parse(repo, env, "refs/heads/feature^")
        feature_parents = run_git(
            ["rev-list", "--parents", "-n", "1", "refs/heads/feature"], repo, env
        ).stdout.strip().split()[1:]
        feature_tree = after_repair_snapshot["branch_trees"]["feature"]
        main_files = tree_entries(repo, env, "refs/heads/main")
        feature_files = tree_entries(repo, env, "refs/heads/feature")
        todo_exists_after_repair = todo_path.exists()
        todo_text_after_repair = (
            todo_path.read_text(encoding="utf-8") if todo_exists_after_repair else None
        )

        record_check(checks, "step_4_repaired", "head_symbolic_ref", "refs/heads/feature", after_repair_snapshot["head_symbolic_ref"])
        record_check(checks, "step_4_repaired", "feature_parent_oid", commit_b, feature_parent)
        record_check(checks, "step_4_repaired", "feature_parents_list", [commit_b], feature_parents)
        record_check(checks, "step_4_repaired", "feature_tree_equals_C_tree", tree_c, feature_tree)
        record_check(checks, "step_4_repaired", "todo_txt_exists", True, todo_exists_after_repair)
        record_check(checks, "step_4_repaired", "todo_txt_content", "one\n", todo_text_after_repair)
        record_check(checks, "step_4_repaired", "notes_txt_content", "alpha\nbeta\n", notes_path.read_text(encoding="utf-8"))
        record_check(checks, "step_4_repaired", "refs_heads_main_oid", commit_b, after_repair_snapshot["refs"]["refs/heads/main"])
        record_check(checks, "step_4_repaired", "main_tree_equals_B_tree", tree_b, after_repair_snapshot["branch_trees"]["main"])
        record_check(checks, "step_4_repaired", "todo_txt_in_main_tree", False, "todo.txt" in main_files)
        record_check(checks, "step_4_repaired", "todo_txt_present_in_feature_tree", True, "todo.txt" in feature_files)
        record_check(checks, "step_4_repaired", "refs_heads_topic_oid", commit_b, after_repair_snapshot["refs"]["refs/heads/topic"])
        record_check(checks, "step_4_repaired", "status_porcelain", "", after_repair_snapshot["status_porcelain"])
        record_check(checks, "step_4_repaired", "refs_stash_exists", False, after_repair_snapshot["stash_exists"])

        return {
            "task": "R03-T007",
            "status": "PASS",
            "tool_versions": {
                "git": git_version,
                "python": python_version,
            },
            "inputs": {
                "author": AUTHOR_IDENTITY,
                "initial_branch": "main",
                "isolated_git_config": {
                    "GIT_CONFIG_NOSYSTEM": "1",
                    "GIT_CONFIG_SYSTEM": os.devnull,
                    "GIT_CONFIG_GLOBAL": "<temp_home>/.gitconfig",
                    "local_user_name": AUTHOR_NAME,
                    "local_user_email": AUTHOR_EMAIL,
                    "local_commit_gpgsign": False,
                },
                "commits": {
                    "A": {
                        "oid": commit_a,
                        "tree": tree_a,
                        "summary": "creates notes.txt with 'alpha\\n'",
                    },
                    "B": {
                        "oid": commit_b,
                        "tree": tree_b,
                        "summary": "appends 'beta\\n' to notes.txt; branch topic created here",
                    },
                    "C": {
                        "oid": commit_c,
                        "tree": tree_c,
                        "summary": "adds todo.txt with 'one\\n' on main",
                    },
                },
                "initial_branches": {
                    "main": commit_c,
                    "topic": commit_b,
                },
            },
            "cases": {
                "step_1_reset_soft": {
                    "command": "git reset HEAD~ --soft",
                    "returncode": res_reset.returncode,
                    "expected": {
                        "returncode": 0,
                        "refs_heads_main": commit_b,
                        "diff_cached_name_only": "todo.txt",
                        "todo_txt_content": "one\n",
                    },
                    "actual": {
                        "returncode": res_reset.returncode,
                        "refs_heads_main": after_reset_snapshot["refs"]["refs/heads/main"],
                        "diff_cached_name_only": staged_names,
                        "todo_txt_content": todo_text_after_reset,
                    },
                },
                "step_2_stash": {
                    "command": "git stash",
                    "returncode": res_stash.returncode,
                    "expected": {
                        "returncode": 0,
                        "refs_stash_exists": True,
                        "status_porcelain": "",
                        "todo_txt_in_working_tree": False,
                    },
                    "actual": {
                        "returncode": res_stash.returncode,
                        "refs_stash_exists": after_stash_snapshot["stash_exists"],
                        "refs_stash_oid": stash_oid,
                        "status_porcelain": after_stash_snapshot["status_porcelain"],
                        "todo_txt_in_working_tree": "todo.txt" in after_stash_snapshot["working_tree_files"],
                    },
                },
                "failing_case": {
                    "command": "git checkout feature",
                    "returncode": res_bad.returncode,
                    "stderr": res_bad.stderr.strip(),
                    "expected": {
                        "returncode_nonzero": True,
                        "stderr_non_empty": True,
                        "head_symbolic_ref": "refs/heads/main",
                        "head_oid": commit_b,
                        "refs_heads_feature_exists": False,
                        "refs_stash_exists": True,
                        "refs_stash_oid": stash_oid,
                    },
                    "actual": {
                        "returncode": res_bad.returncode,
                        "stderr_non_empty": bool(res_bad.stderr.strip()),
                        "head_symbolic_ref": after_bad_snapshot["head_symbolic_ref"],
                        "head_oid": after_bad_snapshot["head_oid"],
                        "refs_heads_feature_exists": "refs/heads/feature" in after_bad_snapshot["refs"],
                        "refs_stash_exists": after_bad_snapshot["stash_exists"],
                        "refs_stash_oid": after_bad_snapshot["stash_oid"],
                    },
                },
                "repaired_case": {
                    "commands": repaired_runs,
                    "expected": {
                        "all_returncodes_zero": True,
                        "head_symbolic_ref": "refs/heads/feature",
                        "feature_parent": commit_b,
                        "feature_tree": tree_c,
                        "todo_txt_content": "one\n",
                        "refs_heads_main": commit_b,
                        "todo_txt_absent_on_main": True,
                        "refs_heads_topic": commit_b,
                        "status_porcelain": "",
                        "refs_stash_exists": False,
                    },
                    "actual": {
                        "all_returncodes_zero": all(r["returncode"] == 0 for r in repaired_runs),
                        "head_symbolic_ref": after_repair_snapshot["head_symbolic_ref"],
                        "feature_oid": feature_commit,
                        "feature_parent": feature_parent,
                        "feature_tree": feature_tree,
                        "todo_txt_content": todo_text_after_repair,
                        "refs_heads_main": after_repair_snapshot["refs"]["refs/heads/main"],
                        "todo_txt_absent_on_main": "todo.txt" not in main_files,
                        "refs_heads_topic": after_repair_snapshot["refs"]["refs/heads/topic"],
                        "status_porcelain": after_repair_snapshot["status_porcelain"],
                        "refs_stash_exists": after_repair_snapshot["stash_exists"],
                    },
                },
            },
            "snapshots": {
                "initial": initial_snapshot,
                "after_reset_soft": after_reset_snapshot,
                "after_stash": after_stash_snapshot,
                "after_failing_checkout": after_bad_snapshot,
                "after_repaired_workflow": after_repair_snapshot,
            },
            "checks": checks,
        }


def print_summary(report: dict[str, Any]) -> None:
    """Print a concise human-readable verification summary."""
    tools = report["tool_versions"]
    commits = report["inputs"]["commits"]
    failing = report["cases"]["failing_case"]
    repaired = report["cases"]["repaired_case"]
    print("=== R03-T007 Moving Commit Verification Summary ===")
    print(f"Tool versions : {tools['git']} | {tools['python']}")
    print(f"Author        : {report['inputs']['author']}")
    print("Captured dynamic object IDs:")
    for name in ("A", "B", "C"):
        entry = commits[name]
        print(f"  - Commit {name}  : oid={entry['oid']} tree={entry['tree']}")
    print(
        f"  - Repaired  : feature={repaired['actual']['feature_oid']} "
        f"tree={repaired['actual']['feature_tree']}"
    )
    print(
        f"Failing case  : `{failing['command']}` -> rc={failing['returncode']}, "
        f"HEAD={failing['actual']['head_symbolic_ref']}@{failing['actual']['head_oid'][:7]}, "
        f"stash_preserved={failing['actual']['refs_stash_exists']}"
    )
    print(
        f"Repaired case : `git checkout -b feature` + pop/add/commit -> "
        f"HEAD={repaired['actual']['head_symbolic_ref']}@{repaired['actual']['feature_oid'][:7]}, "
        f"feature^{{tree}}==C^{{tree}}, stash_exists={repaired['actual']['refs_stash_exists']}"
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
    """Run checks and emit summary output (and optional JSON report)."""
    args = parse_args(argv)
    try:
        report = verify_workflow()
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
