#!/usr/bin/env python3
"""Verify recovery from an accidental `git rebase main` on `topic`."""

from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path


def run(cmd: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
    """Run a command with check=True and captured UTF-8 output."""
    return subprocess.run(
        cmd,
        cwd=cwd,
        text=True,
        encoding="utf-8",
        capture_output=True,
        check=True,
    )


def git_rev_parse(repo: Path, *args: str) -> str:
    """Return trimmed stdout from `git rev-parse`."""
    return run(["git", "rev-parse", *args], repo).stdout.strip()


def find_pre_rebase_reflog_selector(repo: Path) -> tuple[str, str]:
    """Locate the reflog selector (e.g., HEAD@{2}) immediately before rebase start."""
    out = run(["git", "reflog", "--format=%gd %H %gs"], repo).stdout.strip().splitlines()
    for idx, line in enumerate(out):
        parts = line.split(" ", 2)
        if len(parts) == 3 and parts[2].startswith("rebase (start):"):
            if idx + 1 >= len(out):
                raise AssertionError(f"No reflog entry found before rebase start: {out!r}")
            prev_parts = out[idx + 1].split(" ", 2)
            return prev_parts[0], prev_parts[1]
    raise AssertionError(f"No 'rebase (start):' entry found in reflog: {out!r}")


def verify_recovery_scenario(recovery_method: str) -> dict[str, object]:
    """Run the full temp-repo rebase-and-recovery scenario and verify all assertions."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        repo = Path(tmp_dir) / "repo"
        repo.mkdir()

        # 1. Initialize repository on main with the required student author
        run(["git", "init", "-b", "main"], repo)
        run(["git", "config", "user.name", "Course Student"], repo)
        run(["git", "config", "user.email", "student@example.invalid"], repo)
        run(["git", "config", "commit.gpgsign", "false"], repo)

        # Commit A: create notes.txt with "alpha\n"
        notes_path = repo / "notes.txt"
        notes_path.write_text("alpha\n", encoding="utf-8")
        run(["git", "add", "notes.txt"], repo)
        run(["git", "commit", "-m", "Commit A: create notes.txt"], repo)
        commit_a = git_rev_parse(repo, "HEAD")

        # Commit B: append "beta\n" to notes.txt, then create branch topic at B
        with notes_path.open("a", encoding="utf-8") as handle:
            handle.write("beta\n")
        run(["git", "add", "notes.txt"], repo)
        run(["git", "commit", "-m", "Commit B: append beta to notes.txt"], repo)
        commit_b = git_rev_parse(repo, "HEAD")
        run(["git", "branch", "topic", commit_b], repo)

        # Commit C: create todo.txt with "one\n" on main
        todo_path = repo / "todo.txt"
        todo_path.write_text("one\n", encoding="utf-8")
        run(["git", "add", "todo.txt"], repo)
        run(["git", "commit", "-m", "Commit C: create todo.txt"], repo)
        commit_c = git_rev_parse(repo, "HEAD")

        # 2. Switch to topic and capture pre-rebase state dynamically
        run(["git", "switch", "topic"], repo)
        pre_rebase_commit = git_rev_parse(repo, "HEAD")
        pre_rebase_tree = git_rev_parse(repo, "HEAD^{tree}")
        pre_rebase_branch = git_rev_parse(repo, "--abbrev-ref", "HEAD")

        assert pre_rebase_commit == commit_b, (
            f"Expected topic at Commit B ({commit_b}), got {pre_rebase_commit}"
        )
        assert pre_rebase_branch == "topic", (
            f"Expected HEAD on 'topic', got {pre_rebase_branch!r}"
        )
        assert notes_path.read_text(encoding="utf-8") == "alpha\nbeta\n"
        assert not todo_path.exists(), "todo.txt should not exist on topic before rebase"

        # 3. Reversible mistake: rebase topic onto main
        run(["git", "rebase", "main"], repo)

        post_rebase_commit = git_rev_parse(repo, "HEAD")
        post_rebase_tree = git_rev_parse(repo, "HEAD^{tree}")
        log_after_mistake = run(
            ["git", "log", "--oneline", "--decorate", "--all"], repo
        ).stdout.strip()
        reflog_after_mistake = run(["git", "reflog", "-n", "6"], repo).stdout.strip()

        # Verify that the rebase genuinely changed topic's commit, tree, and working files
        assert post_rebase_commit != pre_rebase_commit, (
            "Expected rebase onto main to change topic's commit hash"
        )
        assert post_rebase_commit == commit_c, (
            f"Expected topic after rebase to match Commit C ({commit_c}), got {post_rebase_commit}"
        )
        assert post_rebase_tree != pre_rebase_tree, (
            "Expected rebase onto main to change HEAD^{tree}"
        )
        assert todo_path.exists() and todo_path.read_text(encoding="utf-8") == "one\n", (
            "Expected todo.txt to appear on topic after rebasing onto main"
        )

        # 4. Identify recovery point via ORIG_HEAD and git reflog, then recover
        orig_head = git_rev_parse(repo, "ORIG_HEAD")
        reflog_selector, reflog_commit = find_pre_rebase_reflog_selector(repo)
        topic_prev_reflog = git_rev_parse(repo, "topic@{1}")

        assert orig_head == pre_rebase_commit, (
            f"Expected ORIG_HEAD ({orig_head}) to match pre-rebase commit ({pre_rebase_commit})"
        )
        assert reflog_commit == pre_rebase_commit, (
            f"Expected {reflog_selector} ({reflog_commit}) to match pre-rebase commit ({pre_rebase_commit})"
        )
        assert topic_prev_reflog == pre_rebase_commit, (
            f"Expected topic@{{1}} ({topic_prev_reflog}) to match pre-rebase commit ({pre_rebase_commit})"
        )

        reset_target = "ORIG_HEAD" if recovery_method == "ORIG_HEAD" else reflog_selector
        run(["git", "reset", "--hard", reset_target], repo)

        # 5. Capture and assert recovered state
        recovered_commit = git_rev_parse(repo, "HEAD")
        recovered_topic_ref = git_rev_parse(repo, "topic")
        recovered_main_ref = git_rev_parse(repo, "main")
        recovered_tree = git_rev_parse(repo, "HEAD^{tree}")
        recovered_branch = git_rev_parse(repo, "--abbrev-ref", "HEAD")
        recovered_status = run(["git", "status", "--porcelain"], repo).stdout
        tracked_files = run(["git", "ls-files"], repo).stdout.strip().splitlines()
        recovered_notes = notes_path.read_text(encoding="utf-8")
        todo_present = todo_path.exists()
        log_after_recovery = run(
            ["git", "log", "--oneline", "--decorate", "--all"], repo
        ).stdout.strip()

        # Assertion 1: Recovered commit hash equals saved pre-rebase commit hash
        assert recovered_commit == pre_rebase_commit, (
            f"Expected recovered commit {pre_rebase_commit}, got {recovered_commit}"
        )
        assert recovered_topic_ref == pre_rebase_commit, (
            f"Expected topic ref {pre_rebase_commit}, got {recovered_topic_ref}"
        )

        # Assertion 2: Recovered tree hash (HEAD^{tree}) equals saved pre-rebase tree hash
        assert recovered_tree == pre_rebase_tree, (
            f"Expected recovered tree {pre_rebase_tree}, got {recovered_tree}"
        )

        # Assertion 3: notes.txt is "alpha\nbeta\n" and todo.txt is absent on topic
        assert recovered_notes == "alpha\nbeta\n", (
            f"Expected notes.txt == 'alpha\\nbeta\\n', got {recovered_notes!r}"
        )
        assert not todo_present and "todo.txt" not in tracked_files, (
            f"Expected todo.txt absent on topic, exists={todo_present}, tracked={tracked_files!r}"
        )

        # Additional state integrity checks
        assert recovered_branch == "topic", (
            f"Expected HEAD attached to 'topic', got {recovered_branch!r}"
        )
        assert recovered_main_ref == commit_c, (
            f"Expected main untouched at {commit_c}, got {recovered_main_ref}"
        )
        assert recovered_status == "", (
            f"Expected clean git status, got {recovered_status!r}"
        )

        return {
            "recovery_method": recovery_method,
            "reset_target": reset_target,
            "commit_a": commit_a,
            "commit_b": commit_b,
            "commit_c": commit_c,
            "pre_rebase_commit": pre_rebase_commit,
            "pre_rebase_tree": pre_rebase_tree,
            "post_rebase_commit": post_rebase_commit,
            "post_rebase_tree": post_rebase_tree,
            "orig_head": orig_head,
            "reflog_selector": reflog_selector,
            "recovered_commit": recovered_commit,
            "recovered_tree": recovered_tree,
            "recovered_branch": recovered_branch,
            "recovered_main_ref": recovered_main_ref,
            "recovered_status": recovered_status,
            "recovered_notes": recovered_notes,
            "todo_present": todo_present,
            "tracked_files": tracked_files,
            "log_after_mistake": log_after_mistake,
            "reflog_after_mistake": reflog_after_mistake,
            "log_after_recovery": log_after_recovery,
        }


def main() -> int:
    try:
        git_ver = subprocess.run(
            ["git", "--version"], text=True, capture_output=True, check=True
        ).stdout.strip()
        py_ver = f"Python {sys.version.split()[0]}"

        orig_result = verify_recovery_scenario("ORIG_HEAD")
        reflog_result = verify_recovery_scenario("reflog")

        print("=== R03-T003 Rebase Recovery Verification Summary ===")
        print(f"Tool versions : {git_ver} | {py_ver}")
        print("Inputs        :")
        print("  - branch    : main (A <- B <- C), topic created at B")
        print("  - author    : Course Student <student@example.invalid>")
        print("  - Commit A  : notes.txt = 'alpha\\n'")
        print("  - Commit B  : append 'beta\\n' to notes.txt; branch topic at B")
        print("  - Commit C  : todo.txt = 'one\\n'")
        print("  - mistake   : `git switch topic` followed by `git rebase main`")
        print("  - recovery  : `git reset --hard ORIG_HEAD` and `git reset --hard <reflog-entry>`")

        for result in (orig_result, reflog_result):
            print(f"\n--- Run ({result['recovery_method']} via `git reset --hard {result['reset_target']}`) ---")
            print(f"  Commit A            : {result['commit_a']}")
            print(f"  Commit B (pre)      : {result['pre_rebase_commit']} (tree {result['pre_rebase_tree']})")
            print(f"  Commit C (main)     : {result['commit_c']}")
            print(f"  Post-rebase topic   : {result['post_rebase_commit']} (tree {result['post_rebase_tree']})")
            print(f"  ORIG_HEAD           : {result['orig_head']}")
            print(f"  Reflog entry        : {result['reflog_selector']}")
            print(f"  [PASS] Commit hash  : expected={result['pre_rebase_commit']} | actual={result['recovered_commit']}")
            print(f"  [PASS] Tree hash    : expected={result['pre_rebase_tree']} | actual={result['recovered_tree']}")
            print(f"  [PASS] notes.txt    : expected='alpha\\nbeta\\n' | actual={result['recovered_notes']!r}")
            print(f"  [PASS] todo.txt     : expected=absent (tracked=['notes.txt']) | actual=present={result['todo_present']}, tracked={result['tracked_files']}")
            print(f"  [PASS] Branch/main  : expected=HEAD->topic, main==C, clean | actual=HEAD->{result['recovered_branch']}, main=={result['recovered_main_ref']}, status={result['recovered_status']!r}")
            print("  Reflog after mistake:")
            for line in str(result["reflog_after_mistake"]).splitlines():
                print(f"    {line}")
            print("  Log after mistake:")
            for line in str(result["log_after_mistake"]).splitlines():
                print(f"    {line}")
            print("  Log after recovery:")
            for line in str(result["log_after_recovery"]).splitlines():
                print(f"    {line}")

        print("\nRESULT: PASS (all assertions succeeded)")
        return 0
    except (AssertionError, subprocess.CalledProcessError, SystemExit) as exc:
        print(f"RESULT: FAIL ({exc})", file=sys.stderr)
        if isinstance(exc, subprocess.CalledProcessError):
            if exc.stdout:
                print(f"stdout:\n{exc.stdout}", file=sys.stderr)
            if exc.stderr:
                print(f"stderr:\n{exc.stderr}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
