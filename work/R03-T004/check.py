#!/usr/bin/env python3
"""Verify local and remote ref behavior for `git branch --delete`, `--delete --force`, and `-D`."""

from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path


def run(
    cmd: list[str],
    cwd: Path,
    *,
    check: bool = True,
) -> subprocess.CompletedProcess[str]:
    """Run a command with UTF-8 output capture and optional strict exit checking."""
    return subprocess.run(
        cmd,
        cwd=cwd,
        text=True,
        encoding="utf-8",
        capture_output=True,
        check=check,
    )


def ref_exists(repo: Path, ref: str) -> bool:
    """Return True if the exact ref exists in the given Git repository."""
    res = run(["git", "show-ref", "--verify", "--quiet", ref], repo, check=False)
    return res.returncode == 0


def rev_parse(repo: Path, ref: str) -> str:
    """Resolve a ref or revision to its full object ID."""
    return run(["git", "rev-parse", ref], repo).stdout.strip()


def show_refs(repo: Path) -> dict[str, str]:
    """Return a mapping of full ref names to object IDs in the given repository."""
    out = run(["git", "show-ref"], repo).stdout.strip()
    refs: dict[str, str] = {}
    for line in out.splitlines():
        oid, ref = line.split(" ", 1)
        refs[ref] = oid
    return refs


def verify_delete_branch_locally() -> int:
    """Create temporary local + bare remote repos and verify branch deletion semantics."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_path = Path(tmp_dir)
        remote_repo = tmp_path / "remote.git"
        local_repo = tmp_path / "local"
        remote_repo.mkdir()
        local_repo.mkdir()

        # Initialize bare remote (file:// URL) and local repo with default branch main
        run(["git", "init", "--bare", "-b", "main"], remote_repo)
        remote_url = remote_repo.as_uri()

        run(["git", "init", "-b", "main"], local_repo)
        run(["git", "config", "user.name", "Course Student"], local_repo)
        run(["git", "config", "user.email", "student@example.invalid"], local_repo)
        run(["git", "config", "commit.gpgsign", "false"], local_repo)
        run(["git", "remote", "add", "origin", remote_url], local_repo)

        # Commit A: notes.txt = "alpha\n"
        notes_path = local_repo / "notes.txt"
        notes_path.write_text("alpha\n", encoding="utf-8")
        run(["git", "add", "notes.txt"], local_repo)
        run(["git", "commit", "-m", "Commit A: add notes.txt"], local_repo)
        commit_a = rev_parse(local_repo, "HEAD")

        # Commit B: append "beta\n" to notes.txt, create branch topic at B
        with notes_path.open("a", encoding="utf-8") as handle:
            handle.write("beta\n")
        run(["git", "add", "notes.txt"], local_repo)
        run(["git", "commit", "-m", "Commit B: append beta to notes.txt"], local_repo)
        commit_b = rev_parse(local_repo, "HEAD")
        run(["git", "branch", "topic", commit_b], local_repo)

        # Commit C: todo.txt = "one\n"
        todo_path = local_repo / "todo.txt"
        todo_path.write_text("one\n", encoding="utf-8")
        run(["git", "add", "todo.txt"], local_repo)
        run(["git", "commit", "-m", "Commit C: add todo.txt"], local_repo)
        commit_c = rev_parse(local_repo, "HEAD")

        # Push main and topic without -u so remote refs and tracking refs exist
        run(["git", "push", "origin", "main", "topic"], local_repo)

        results: list[tuple[str, str, str]] = []

        # --- Phase 1: Checked out on topic ---
        run(["git", "checkout", "topic"], local_repo)
        head_sym_phase1 = run(["git", "symbolic-ref", "HEAD"], local_repo).stdout.strip()
        assert head_sym_phase1 == "refs/heads/topic", f"Expected HEAD on topic, got {head_sym_phase1}"

        for flag_label, cmd in [
            ("--delete", ["git", "branch", "--delete", "topic"]),
            ("--delete --force", ["git", "branch", "--delete", "--force", "topic"]),
            ("-D", ["git", "branch", "-D", "topic"]),
        ]:
            res = run(cmd, local_repo, check=False)
            assert res.returncode != 0, f"Expected {cmd} to fail while on topic, got rc=0"
            assert "cannot delete branch 'topic'" in res.stderr, (
                f"Expected worktree error deleting active topic with {flag_label}, got: {res.stderr!r}"
            )
            results.append(
                (
                    f"On topic: {' '.join(cmd)}",
                    "rc != 0 (cannot delete branch 'topic')",
                    f"rc={res.returncode} ({res.stderr.splitlines()[0]})",
                )
            )

        res_del_main = run(["git", "branch", "--delete", "main"], local_repo, check=False)
        assert res_del_main.returncode != 0, "Expected --delete main from topic to fail (unmerged)"
        assert "not fully merged" in res_del_main.stderr, (
            f"Expected 'not fully merged' error for main, got: {res_del_main.stderr!r}"
        )
        results.append(
            (
                "On topic: git branch --delete main",
                "rc != 0 (not fully merged into topic)",
                f"rc={res_del_main.returncode} ({res_del_main.stderr.splitlines()[0]})",
            )
        )

        # Verify all refs remained fixed after failed Phase 1 deletions
        assert rev_parse(local_repo, "refs/heads/topic") == commit_b
        assert rev_parse(local_repo, "refs/heads/main") == commit_c
        assert rev_parse(local_repo, "refs/remotes/origin/topic") == commit_b
        assert rev_parse(local_repo, "refs/remotes/origin/main") == commit_c
        assert rev_parse(remote_repo, "refs/heads/topic") == commit_b
        assert rev_parse(remote_repo, "refs/heads/main") == commit_c

        # --- Phase 2: Switch to main; delete merged topic at B with --delete ---
        run(["git", "checkout", "main"], local_repo)
        head_sym_phase2 = run(["git", "symbolic-ref", "HEAD"], local_repo).stdout.strip()
        assert head_sym_phase2 == "refs/heads/main", f"Expected HEAD on main, got {head_sym_phase2}"

        res_merged = run(["git", "branch", "--delete", "topic"], local_repo)
        assert not ref_exists(local_repo, "refs/heads/topic"), "Expected refs/heads/topic to be deleted"
        assert rev_parse(local_repo, "refs/heads/main") == commit_c
        assert rev_parse(local_repo, "refs/remotes/origin/topic") == commit_b
        assert rev_parse(local_repo, "refs/remotes/origin/main") == commit_c
        assert rev_parse(remote_repo, "refs/heads/topic") == commit_b
        assert rev_parse(remote_repo, "refs/heads/main") == commit_c
        results.append(
            (
                "On main: git branch --delete topic (merged at B)",
                "rc=0, refs/heads/topic deleted",
                f"rc={res_merged.returncode}, deleted={not ref_exists(local_repo, 'refs/heads/topic')}",
            )
        )

        # --- Phase 3: Unmerged Commit D on topic: --delete fails vs --delete --force & -D succeed ---
        run(["git", "checkout", "-b", "topic", commit_b], local_repo)
        draft_path = local_repo / "draft.txt"
        draft_path.write_text("wip\n", encoding="utf-8")
        run(["git", "add", "draft.txt"], local_repo)
        run(["git", "commit", "-m", "Commit D: unmerged work on topic"], local_repo)
        commit_d = rev_parse(local_repo, "HEAD")

        run(["git", "checkout", "main"], local_repo)

        # --delete must fail on unmerged topic
        res_unmerged = run(["git", "branch", "--delete", "topic"], local_repo, check=False)
        assert res_unmerged.returncode != 0, "Expected --delete on unmerged topic to fail"
        assert "not fully merged" in res_unmerged.stderr, (
            f"Expected 'not fully merged' error, got: {res_unmerged.stderr!r}"
        )
        assert rev_parse(local_repo, "refs/heads/topic") == commit_d, (
            "Expected refs/heads/topic to remain at Commit D after failed --delete"
        )
        results.append(
            (
                "On main: git branch --delete topic (unmerged at D)",
                "rc != 0 (not fully merged), topic stays at D",
                f"rc={res_unmerged.returncode}, topic={rev_parse(local_repo, 'refs/heads/topic')[:7]}",
            )
        )

        # --delete --force must succeed on unmerged topic without affecting main or remote refs
        res_force = run(["git", "branch", "--delete", "--force", "topic"], local_repo)
        assert not ref_exists(local_repo, "refs/heads/topic"), (
            "Expected --delete --force to delete refs/heads/topic"
        )
        results.append(
            (
                "On main: git branch --delete --force topic (unmerged at D)",
                "rc=0, refs/heads/topic deleted",
                f"rc={res_force.returncode}, deleted={not ref_exists(local_repo, 'refs/heads/topic')}",
            )
        )

        # Recreate topic at D and verify -D behaves identically to --delete --force
        run(["git", "branch", "topic", commit_d], local_repo)
        assert ref_exists(local_repo, "refs/heads/topic")
        res_dash_d = run(["git", "branch", "-D", "topic"], local_repo)
        assert not ref_exists(local_repo, "refs/heads/topic"), (
            "Expected -D to delete refs/heads/topic"
        )
        results.append(
            (
                "On main: git branch -D topic (unmerged at D)",
                "rc=0, refs/heads/topic deleted",
                f"rc={res_dash_d.returncode}, deleted={not ref_exists(local_repo, 'refs/heads/topic')}",
            )
        )

        # Final verification of all remaining local and remote refs
        local_refs_after = show_refs(local_repo)
        remote_refs_after = show_refs(remote_repo)
        head_final = run(["git", "symbolic-ref", "HEAD"], local_repo).stdout.strip()

        expected_local_refs = {
            "refs/heads/main": commit_c,
            "refs/remotes/origin/main": commit_c,
            "refs/remotes/origin/topic": commit_b,
        }
        expected_remote_refs = {
            "refs/heads/main": commit_c,
            "refs/heads/topic": commit_b,
        }

        assert head_final == "refs/heads/main", f"Expected HEAD at refs/heads/main, got {head_final}"
        assert local_refs_after == expected_local_refs, (
            f"Unexpected local refs: expected {expected_local_refs}, got {local_refs_after}"
        )
        assert remote_refs_after == expected_remote_refs, (
            f"Unexpected remote refs: expected {expected_remote_refs}, got {remote_refs_after}"
        )

        results.append(
            (
                "Local refs preserved (refs/heads/main, refs/remotes/origin/*)",
                f"main={commit_c[:7]}, origin/main={commit_c[:7]}, origin/topic={commit_b[:7]}",
                f"main={local_refs_after['refs/heads/main'][:7]}, "
                f"origin/main={local_refs_after['refs/remotes/origin/main'][:7]}, "
                f"origin/topic={local_refs_after['refs/remotes/origin/topic'][:7]}",
            )
        )
        results.append(
            (
                "Bare remote refs untouched (origin refs/heads/*)",
                f"main={commit_c[:7]}, topic={commit_b[:7]}",
                f"main={remote_refs_after['refs/heads/main'][:7]}, "
                f"topic={remote_refs_after['refs/heads/topic'][:7]}",
            )
        )

        git_ver = run(["git", "--version"], local_repo).stdout.strip()
        py_ver = f"Python {sys.version.split()[0]}"

        print("=== R03-T004 Delete Branch Locally Verification Summary ===")
        print(f"Tool versions : {git_ver} | {py_ver}")
        print("Inputs        :")
        print("  - author    : Course Student <student@example.invalid>")
        print("  - remote    : local bare repository via file:// URL")
        print("  - Commit A  : notes.txt = 'alpha\\n'")
        print("  - Commit B  : append 'beta\\n' to notes.txt; branch topic created at B")
        print("  - Commit C  : todo.txt = 'one\\n' on main")
        print("  - Commit D  : draft.txt = 'wip\\n' (unmerged local commit on topic)")
        print("Captured hashes (via git rev-parse):")
        print(f"  - Commit A  : {commit_a}")
        print(f"  - Commit B  : {commit_b}")
        print(f"  - Commit C  : {commit_c}")
        print(f"  - Commit D  : {commit_d}")
        print("Expected vs. Actual:")
        for label, expected, actual in results:
            print(f"  [PASS] {label}")
            print(f"         expected: {expected}")
            print(f"         actual  : {actual}")
        print("Final local refs (git show-ref):")
        for ref, oid in sorted(local_refs_after.items()):
            print(f"  {oid} {ref}")
        print("Final bare remote refs (git show-ref):")
        for ref, oid in sorted(remote_refs_after.items()):
            print(f"  {oid} {ref}")
        print("RESULT: PASS (all assertions succeeded)")
        return 0


def main() -> int:
    try:
        return verify_delete_branch_locally()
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
