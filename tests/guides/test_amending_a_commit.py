#!/usr/bin/env python3
"""Focused isolated test suite for `docs/additional-material/git_workflow_scenarios/amending-a-commit.md`."""

from __future__ import annotations

import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from typing import Any

AUTHOR_NAME = "Course Student"
AUTHOR_EMAIL = "student@example.invalid"
AUTHOR_IDENTITY = f"{AUTHOR_NAME} <{AUTHOR_EMAIL}>"
AMENDED_MESSAGE = "Add todo.txt with two items"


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


def status_porcelain(repo: Path, env: dict[str, str]) -> str:
    """Return `git status --porcelain` output without stripping leading status columns."""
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


def run_amending_scenario(omit_amend: bool = False) -> dict[str, Any]:
    """Run the isolated `amending-a-commit.md` workflow against a file:// bare remote.

    When ``omit_amend=True``, skips ``git commit --amend`` so assertions must fail.
    """
    tmp_path: Path | None = None
    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_path = Path(tmp_dir)
        home_dir = tmp_path / "home"
        home_dir.mkdir()
        (home_dir / ".gitconfig").write_text("", encoding="utf-8")

        remote_repo = tmp_path / "remote.git"
        remote_repo.mkdir()
        local_repo = tmp_path / "local"
        local_repo.mkdir()
        env = build_isolated_env(home_dir)

        # Initialize bare remote (file://) and local repo on branch main.
        run_git(["init", "--bare", "-b", "main"], remote_repo, env)
        remote_url = remote_repo.as_uri()

        run_git(["init", "-b", "main"], local_repo, env)
        run_git(["config", "--local", "user.name", AUTHOR_NAME], local_repo, env)
        run_git(["config", "--local", "user.email", AUTHOR_EMAIL], local_repo, env)
        run_git(["config", "--local", "commit.gpgsign", "false"], local_repo, env)
        run_git(["remote", "add", "origin", remote_url], local_repo, env)

        global_cfg = run_git(["config", "--list", "--global"], local_repo, env, check=False)
        assert global_cfg.returncode == 0, (
            f"Expected empty isolated global Git config exit 0, got rc={global_cfg.returncode}"
        )
        assert global_cfg.stdout.strip() == "", (
            f"Expected empty isolated global Git config, got {global_cfg.stdout!r}"
        )

        # Commit A: creates notes.txt with "alpha\n"
        notes_path = local_repo / "notes.txt"
        notes_path.write_text("alpha\n", encoding="utf-8")
        run_git(["add", "notes.txt"], local_repo, env)
        run_git(["commit", "-m", "Commit A: add notes.txt"], local_repo, env)
        commit_a = rev_parse(local_repo, env, "HEAD")

        # Commit B: appends "beta\n" to notes.txt; create branch topic at B
        with notes_path.open("a", encoding="utf-8") as handle:
            handle.write("beta\n")
        run_git(["add", "notes.txt"], local_repo, env)
        run_git(["commit", "-m", "Commit B: append beta to notes.txt"], local_repo, env)
        commit_b = rev_parse(local_repo, env, "HEAD")
        run_git(["branch", "topic", commit_b], local_repo, env)

        # Commit C: adds todo.txt with "one\n" on main
        todo_path = local_repo / "todo.txt"
        todo_path.write_text("one\n", encoding="utf-8")
        run_git(["add", "todo.txt"], local_repo, env)
        run_git(["commit", "-m", "Commit C: add todo.txt"], local_repo, env)
        commit_c = rev_parse(local_repo, env, "HEAD")

        for label, cid in (("A", commit_a), ("B", commit_b), ("C", commit_c)):
            author = run_git(["show", "-s", "--format=%an <%ae>", cid], local_repo, env).stdout.strip()
            assert author == AUTHOR_IDENTITY, (
                f"Expected author {AUTHOR_IDENTITY!r} on Commit {label}, got {author!r}"
            )

        # Push main and topic to file:// bare remote while keeping HEAD on main at C.
        run_git(["push", "origin", "main", "topic"], local_repo, env)
        assert symbolic_ref(local_repo, env, "HEAD") == "refs/heads/main", "HEAD must remain on main"
        assert rev_parse(local_repo, env, "refs/heads/main") == commit_c, "local main must start at C"
        assert rev_parse(local_repo, env, "refs/heads/topic") == commit_b, "local topic must start at B"
        assert rev_parse(remote_repo, env, "refs/heads/main") == commit_c, "remote main must start at C"
        assert rev_parse(remote_repo, env, "refs/heads/topic") == commit_b, "remote topic must start at B"

        # Guide workflow: append "two\n" to todo.txt, git add todo.txt, git commit --amend -m ...
        with todo_path.open("a", encoding="utf-8") as handle:
            handle.write("two\n")
        run_git(["add", "todo.txt"], local_repo, env)

        if not omit_amend:
            run_git(["commit", "--amend", "-m", AMENDED_MESSAGE], local_repo, env)

        # Assert amended commit invariants (all of these must fail when omit_amend=True).
        main_after_amend = rev_parse(local_repo, env, "refs/heads/main")
        assert main_after_amend != commit_c, (
            f"Expected refs/heads/main to change from Commit C ({commit_c}) after `git commit --amend`, "
            f"still at {main_after_amend}"
        )

        main_parent = rev_parse(local_repo, env, "refs/heads/main^")
        assert main_parent == commit_b, (
            f"Expected main^ to equal Commit B ({commit_b}), got {main_parent}"
        )

        commit_count = int(
            run_git(["rev-list", "--count", "main"], local_repo, env).stdout.strip()
        )
        assert commit_count == 3, f"Expected commit count 3 on main after amend, got {commit_count}"

        commit_message = run_git(
            ["log", "-1", "--pretty=%s", "main"], local_repo, env
        ).stdout.strip()
        assert commit_message == AMENDED_MESSAGE, (
            f"Expected commit message {AMENDED_MESSAGE!r}, got {commit_message!r}"
        )

        todo_content = todo_path.read_text(encoding="utf-8")
        assert todo_content == "one\ntwo\n", f"Expected todo.txt 'one\\ntwo\\n', got {todo_content!r}"

        clean_status = status_porcelain(local_repo, env)
        assert clean_status == "", f"Expected clean working tree after amend, got {clean_status!r}"

        topic_local_after = rev_parse(local_repo, env, "refs/heads/topic")
        assert topic_local_after == commit_b, (
            f"Expected refs/heads/topic to remain at Commit B ({commit_b}), got {topic_local_after}"
        )

        # Non-force push must fail because local main diverged from remote C.
        non_force_push = run_git(["push", "origin", "main"], local_repo, env, check=False)
        assert non_force_push.returncode != 0, (
            "Expected non-force `git push origin main` to fail after amending pushed commit"
        )
        assert non_force_push.stderr.strip() != "", (
            "Expected non-empty stderr on rejected non-force push"
        )
        assert rev_parse(remote_repo, env, "refs/heads/main") == commit_c, (
            "Expected bare remote main to remain at Commit C after rejected non-force push"
        )

        # Safe force push with --force-with-lease updates remote main cleanly.
        lease_push = run_git(["push", "--force-with-lease", "origin", "main"], local_repo, env)
        assert lease_push.returncode == 0, (
            f"Expected `git push --force-with-lease origin main` exit 0, got {lease_push.returncode}"
        )

        remote_main_after = rev_parse(remote_repo, env, "refs/heads/main")
        origin_main_tracking = rev_parse(local_repo, env, "refs/remotes/origin/main")
        remote_topic_after = rev_parse(remote_repo, env, "refs/heads/topic")

        assert remote_main_after == main_after_amend, (
            f"Expected bare remote main {main_after_amend}, got {remote_main_after}"
        )
        assert origin_main_tracking == main_after_amend, (
            f"Expected refs/remotes/origin/main {main_after_amend}, got {origin_main_tracking}"
        )
        assert remote_topic_after == commit_b, (
            f"Expected bare remote topic to remain at B ({commit_b}), got {remote_topic_after}"
        )

        local_refs_final = show_refs(local_repo, env)
        remote_refs_final = show_refs(remote_repo, env)

    assert tmp_path is not None and not tmp_path.exists(), (
        f"Expected TemporaryDirectory {tmp_path} to be cleaned up on exit"
    )

    return {
        "author": AUTHOR_IDENTITY,
        "commits": {
            "A": commit_a,
            "B": commit_b,
            "C": commit_c,
            "C_amended": main_after_amend,
        },
        "expected": {
            "amended_differs_from_C": True,
            "main_parent": commit_b,
            "main_commit_count": 3,
            "commit_message": AMENDED_MESSAGE,
            "todo_txt": "one\ntwo\n",
            "status_porcelain": "",
            "local_topic": commit_b,
            "non_force_push_returncode_nonzero": True,
            "force_with_lease_returncode": 0,
            "remote_main": main_after_amend,
            "origin_main_tracking": main_after_amend,
            "remote_topic": commit_b,
            "temp_dir_cleaned_up": True,
        },
        "actual": {
            "amended_differs_from_C": main_after_amend != commit_c,
            "main_parent": main_parent,
            "main_commit_count": commit_count,
            "commit_message": commit_message,
            "todo_txt": todo_content,
            "status_porcelain": clean_status,
            "local_topic": topic_local_after,
            "non_force_push_returncode": non_force_push.returncode,
            "non_force_push_returncode_nonzero": non_force_push.returncode != 0,
            "non_force_push_stderr": non_force_push.stderr.strip(),
            "force_with_lease_returncode": lease_push.returncode,
            "remote_main": remote_main_after,
            "origin_main_tracking": origin_main_tracking,
            "remote_topic": remote_topic_after,
            "temp_dir_cleaned_up": not tmp_path.exists(),
        },
        "final_refs": {
            "local": local_refs_final,
            "remote": remote_refs_final,
        },
        "temp_dir_path": str(tmp_path),
    }


class TestAmendingACommit(unittest.TestCase):
    """Verify the `amending-a-commit.md` workflow, failure modes, and cleanup."""

    def test_happy_path_amend_and_force_with_lease(self) -> None:
        result = run_amending_scenario(omit_amend=False)
        self.assertEqual(result["actual"]["amended_differs_from_C"], True)
        self.assertEqual(result["actual"]["main_parent"], result["commits"]["B"])
        self.assertEqual(result["actual"]["main_commit_count"], 3)
        self.assertEqual(result["actual"]["commit_message"], AMENDED_MESSAGE)
        self.assertEqual(result["actual"]["todo_txt"], "one\ntwo\n")
        self.assertEqual(result["actual"]["status_porcelain"], "")
        self.assertEqual(result["actual"]["local_topic"], result["commits"]["B"])
        self.assertTrue(result["actual"]["non_force_push_returncode_nonzero"])
        self.assertEqual(result["actual"]["force_with_lease_returncode"], 0)
        self.assertEqual(result["actual"]["remote_main"], result["commits"]["C_amended"])
        self.assertEqual(result["actual"]["origin_main_tracking"], result["commits"]["C_amended"])
        self.assertEqual(result["actual"]["remote_topic"], result["commits"]["B"])
        self.assertTrue(result["actual"]["temp_dir_cleaned_up"])

    def test_deliberate_omission_fails(self) -> None:
        with self.assertRaises(AssertionError) as ctx:
            run_amending_scenario(omit_amend=True)
        self.assertIn("git commit --amend", str(ctx.exception))

    def test_child_failure_propagation_and_temp_dir_cleanup(self) -> None:
        created_dir: Path | None = None
        with tempfile.TemporaryDirectory() as tmp_dir:
            created_dir = Path(tmp_dir)
            self.assertTrue(created_dir.exists())

            home_dir = created_dir / "home"
            home_dir.mkdir()
            (home_dir / ".gitconfig").write_text("", encoding="utf-8")
            repo = created_dir / "repo"
            repo.mkdir()
            env = build_isolated_env(home_dir)

            run_git(["init", "-b", "main"], repo, env)
            with self.assertRaises(subprocess.CalledProcessError) as exc_info:
                run_git(["rev-parse", "--verify", "refs/heads/does-not-exist"], repo, env)
            self.assertNotEqual(exc_info.exception.returncode, 0)

        self.assertIsNotNone(created_dir)
        self.assertFalse(created_dir.exists())


if __name__ == "__main__":
    unittest.main()
