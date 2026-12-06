#!/usr/bin/env python3
"""Verify Git state transitions when squashing commits B and C on branch main."""

from __future__ import annotations

import os
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path


def run(cmd: list[str], cwd: Path, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    """Run a command strictly with check=True and captured UTF-8 output."""
    return subprocess.run(
        cmd,
        cwd=cwd,
        env=env,
        text=True,
        encoding="utf-8",
        capture_output=True,
        check=True,
    )


def git_rev_parse(repo: Path, *args: str) -> str:
    """Return trimmed stdout from `git rev-parse`."""
    return run(["git", "rev-parse", *args], repo).stdout.strip()


def write_rebase_editors(tmp_path: Path) -> tuple[Path, Path]:
    """Create non-interactive sequence and commit-message editor scripts."""
    seq_editor = tmp_path / "seq_editor.py"
    seq_editor.write_text(
        "\n".join(
            [
                "from pathlib import Path",
                "import sys",
                "todo_file = Path(sys.argv[1])",
                "lines = todo_file.read_text(encoding='utf-8').splitlines()",
                "pick_indices = [i for i, line in enumerate(lines) if line.startswith('pick ')]",
                "if len(pick_indices) != 2:",
                "    raise SystemExit(f'Expected 2 pick lines, got {len(pick_indices)}: {lines!r}')",
                "idx = pick_indices[1]",
                "lines[idx] = 'squash ' + lines[idx][len('pick '):]",
                "todo_file.write_text('\\n'.join(lines) + '\\n', encoding='utf-8')",
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    msg_editor = tmp_path / "msg_editor.py"
    msg_editor.write_text(
        "\n".join(
            [
                "from pathlib import Path",
                "import sys",
                "Path(sys.argv[1]).write_text('Commit BC: squash B and C\\n', encoding='utf-8')",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    return seq_editor, msg_editor


def verify_squash() -> int:
    """Create a temporary repo, squash commits B and C, and verify all state facts."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_path = Path(tmp_dir)
        repo = tmp_path / "repo"
        repo.mkdir()

        # Initialize repository on main with required author and non-interactive settings.
        run(["git", "init", "-b", "main"], repo)
        run(["git", "config", "user.name", "Course Student"], repo)
        run(["git", "config", "user.email", "student@example.invalid"], repo)
        run(["git", "config", "commit.gpgsign", "false"], repo)
        run(["git", "config", "core.commentChar", "#"], repo)
        run(["git", "config", "rebase.abbreviateCommands", "false"], repo)
        run(["git", "config", "rebase.autosquash", "false"], repo)

        # Commit A: create notes.txt with "alpha\n"
        notes_path = repo / "notes.txt"
        notes_path.write_text("alpha\n", encoding="utf-8")
        run(["git", "add", "notes.txt"], repo)
        run(["git", "commit", "-m", "Commit A: add notes.txt"], repo)
        commit_a = git_rev_parse(repo, "HEAD")

        # Commit B: append "beta\n" to notes.txt, then create branch topic at B
        with notes_path.open("a", encoding="utf-8") as handle:
            handle.write("beta\n")
        run(["git", "add", "notes.txt"], repo)
        run(["git", "commit", "-m", "Commit B: append beta to notes.txt"], repo)
        commit_b = git_rev_parse(repo, "HEAD")
        run(["git", "branch", "topic", commit_b], repo)

        # Commit C: add todo.txt with "one\n"
        todo_path = repo / "todo.txt"
        todo_path.write_text("one\n", encoding="utf-8")
        run(["git", "add", "todo.txt"], repo)
        run(["git", "commit", "-m", "Commit C: add todo.txt"], repo)
        commit_c = git_rev_parse(repo, "HEAD")

        # Capture pre-squash state
        main_before = git_rev_parse(repo, "main")
        head_ref_before = git_rev_parse(repo, "--abbrev-ref", "HEAD")
        topic_before = git_rev_parse(repo, "topic")
        count_before = int(run(["git", "rev-list", "--count", "main"], repo).stdout.strip())
        tree_before = git_rev_parse(repo, "main^{tree}")
        status_before = run(["git", "status", "--porcelain"], repo).stdout
        log_before = run(["git", "log", "--oneline", "--graph", "--decorate", "--all"], repo).stdout.strip()

        # Perform non-interactive squash of B and C via git rebase -i HEAD~2
        seq_editor, msg_editor = write_rebase_editors(tmp_path)
        rebase_env = {
            **os.environ,
            "GIT_TERMINAL_PROMPT": "0",
            "GIT_SEQUENCE_EDITOR": f"{shlex.quote(sys.executable)} {shlex.quote(str(seq_editor))}",
            "GIT_EDITOR": f"{shlex.quote(sys.executable)} {shlex.quote(str(msg_editor))}",
        }
        run(["git", "rebase", "-i", "HEAD~2"], repo, env=rebase_env)

        # Capture post-squash state
        main_after = git_rev_parse(repo, "main")
        head_commit_after = git_rev_parse(repo, "HEAD")
        head_ref_after = git_rev_parse(repo, "--abbrev-ref", "HEAD")
        head_symbolic_after = run(["git", "symbolic-ref", "HEAD"], repo).stdout.strip()
        topic_after = git_rev_parse(repo, "topic")
        count_after = int(run(["git", "rev-list", "--count", "main"], repo).stdout.strip())
        parent_after = git_rev_parse(repo, "main^")
        tree_after = git_rev_parse(repo, "main^{tree}")
        status_after = run(["git", "status", "--porcelain"], repo).stdout
        staged_diff_after = run(["git", "diff", "--cached", "--name-status"], repo).stdout
        notes_after = notes_path.read_text(encoding="utf-8")
        todo_after = todo_path.read_text(encoding="utf-8")
        log_after = run(["git", "log", "--oneline", "--graph", "--decorate", "--all"], repo).stdout.strip()

        # Verify expected pre-squash state and all post-squash assertions
        assert main_before == commit_c, f"Expected main before squash at {commit_c}, got {main_before}"
        assert topic_before == commit_b, f"Expected topic before squash at {commit_b}, got {topic_before}"
        assert head_ref_before == "main", f"Expected HEAD attached to main before squash, got {head_ref_before}"
        assert count_before == 3, f"Expected 3 commits on main before squash, got {count_before}"
        assert status_before == "", f"Expected clean repo before squash, got {status_before!r}"

        # 1. main points to a new commit hash and commit count dropped from 3 to 2
        assert main_after not in {commit_a, commit_b, commit_c}, (
            f"Expected main to move to a new commit hash, still at {main_after}"
        )
        assert main_after == head_commit_after, (
            f"Expected HEAD commit {head_commit_after} to match main {main_after}"
        )
        assert count_before == 3 and count_after == 2, (
            f"Expected main commit count to drop from 3 to 2, got {count_before} -> {count_after}"
        )
        assert parent_after == commit_a, f"Expected squashed commit parent {commit_a}, got {parent_after}"

        # 2. HEAD is still attached to main
        assert head_ref_after == "main", f"Expected HEAD branch 'main', got {head_ref_after!r}"
        assert head_symbolic_after == "refs/heads/main", (
            f"Expected symbolic HEAD 'refs/heads/main', got {head_symbolic_after!r}"
        )

        # 3. topic still points to the exact original hash of Commit B
        assert topic_after == commit_b, f"Expected topic at original B {commit_b}, got {topic_after}"

        # 4. Index and working tree are clean and file contents are unchanged
        assert status_after == "", f"Expected empty git status --porcelain, got {status_after!r}"
        assert staged_diff_after == "", f"Expected empty staged diff, got {staged_diff_after!r}"
        assert tree_after == tree_before, (
            f"Expected main tree to stay {tree_before}, got {tree_after}"
        )
        assert notes_after == "alpha\nbeta\n", f"Unexpected notes.txt content: {notes_after!r}"
        assert todo_after == "one\n", f"Unexpected todo.txt content: {todo_after!r}"

        # Print clear summary
        git_ver = run(["git", "--version"], repo).stdout.strip()
        py_ver = f"Python {sys.version.split()[0]}"

        checks = [
            ("main moved to new commit hash", f"!= {commit_c} (and != A, B)", f"{main_after} (moved)"),
            ("main commit count (git rev-list --count main)", "3 -> 2", f"{count_before} -> {count_after}"),
            ("squashed commit parent (git rev-parse main^)", commit_a, parent_after),
            ("HEAD attached branch (git rev-parse --abbrev-ref HEAD)", "main (refs/heads/main)", f"{head_ref_after} ({head_symbolic_after})"),
            ("topic ref unchanged (git rev-parse topic)", commit_b, topic_after),
            ("tree snapshot preserved (git rev-parse main^{tree})", tree_before, tree_after),
            ("index & working tree clean (git status --porcelain)", "'' (empty)", repr(status_after)),
            ("notes.txt content", repr("alpha\nbeta\n"), repr(notes_after)),
            ("todo.txt content", repr("one\n"), repr(todo_after)),
        ]

        print("=== R03-T002 Squashing Commits Verification Summary ===")
        print(f"Tool versions : {git_ver} | {py_ver}")
        print("Inputs        :")
        print("  - branch    : main (HEAD -> main), topic created at Commit B")
        print("  - author    : Course Student <student@example.invalid>")
        print("  - Commit A  : notes.txt = 'alpha\\n'")
        print("  - Commit B  : append 'beta\\n' to notes.txt; branch topic at B")
        print("  - Commit C  : todo.txt = 'one\\n'")
        print("  - operation : non-interactive `git rebase -i HEAD~2` (pick B, squash C)")
        print("Captured hashes (via git rev-parse):")
        print(f"  - Commit A  : {commit_a}")
        print(f"  - Commit B  : {commit_b}")
        print(f"  - Commit C  : {commit_c}")
        print(f"  - Squashed  : {main_after}")
        print(f"  - Tree ID   : {tree_after}")
        print("Expected vs. Actual:")
        for label, expected, actual in checks:
            print(f"  [PASS] {label}: expected={expected} | actual={actual}")
        print("Log before:")
        for line in log_before.splitlines():
            print(f"  {line}")
        print("Log after:")
        for line in log_after.splitlines():
            print(f"  {line}")
        print("RESULT: PASS (all assertions succeeded)")
        return 0


def main() -> int:
    try:
        return verify_squash()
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
