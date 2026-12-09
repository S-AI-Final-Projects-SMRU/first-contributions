#!/usr/bin/env python3
"""Verify Git identity quoting, spaced paths, and `--` disambiguation."""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from pathlib import Path


def run_git(
    args: list[str],
    cwd: Path,
    env: dict[str, str],
    *,
    check: bool = True,
) -> subprocess.CompletedProcess[str]:
    """Run a Git subcommand with UTF-8 output capture."""
    return subprocess.run(
        ["git", *args],
        cwd=cwd,
        env=env,
        text=True,
        encoding="utf-8",
        capture_output=True,
        check=check,
    )


def build_isolated_env(home_dir: Path) -> dict[str, str]:
    """Return an isolated environment so user global/system configs are untouched."""
    env = {
        key: value
        for key, value in os.environ.items()
        if not key.startswith("GIT_AUTHOR_")
        and not key.startswith("GIT_COMMITTER_")
        and key not in {"GIT_CONFIG", "GIT_CONFIG_GLOBAL", "GIT_CONFIG_SYSTEM"}
    }
    env["HOME"] = str(home_dir)
    env["GIT_CONFIG_GLOBAL"] = str(home_dir / ".gitconfig")
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    env["GIT_TERMINAL_PROMPT"] = "0"
    return env


def git_rev_parse(repo: Path, env: dict[str, str], *args: str) -> str:
    """Return trimmed stdout from `git rev-parse`."""
    return run_git(["rev-parse", *args], repo, env).stdout.strip()


def verify_workflow() -> int:
    """Exercise configuring-git, spaced paths, `--` disambiguation, and file:// push."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_path = Path(tmp_dir)
        home_dir = tmp_path / "home"
        home_dir.mkdir()
        bare_repo = tmp_path / "remote.git"
        repo = tmp_path / "repo"
        repo.mkdir()
        verify_clone = tmp_path / "verify_clone"
        env = build_isolated_env(home_dir)

        results: list[tuple[str, str, str]] = []

        # Initialize local repo and bare remote on main.
        run_git(["init", "--bare", "-b", "main", str(bare_repo)], tmp_path, env)
        run_git(["init", "-b", "main"], repo, env)
        run_git(["config", "--local", "commit.gpgsign", "false"], repo, env)

        # 1. Unconfigured identity prompt anchor check (using user.useConfigOnly=true).
        notes_path = repo / "notes.txt"
        notes_path.write_text("alpha\n", encoding="utf-8")
        run_git(["add", "notes.txt"], repo, env)
        unset_commit = run_git(
            ["-c", "user.useConfigOnly=true", "commit", "-m", "Commit A: add notes.txt"],
            repo,
            env,
            check=False,
        )
        assert unset_commit.returncode == 128, (
            f"Expected exit 128 for missing identity, got {unset_commit.returncode}"
        )
        assert "*** Please tell me who you are." in unset_commit.stderr
        assert 'git config --global user.email "you@example.com"' in unset_commit.stderr
        assert 'git config --global user.name "Your Name"' in unset_commit.stderr
        results.append(
            (
                "Unset identity `git commit` prompt",
                "rc=128 with identity config hints",
                f"rc={unset_commit.returncode} (prompt anchors matched)",
            )
        )

        # 2. Unquoted vs. quoted `git config --global user.name`.
        unquoted_first = run_git(
            ["config", "--global", "user.name", "Your", "Name"], repo, env, check=False
        )
        assert unquoted_first.returncode == 0
        truncated_name = run_git(
            ["config", "--global", "--get", "user.name"], repo, env
        ).stdout.strip()
        assert truncated_name == "Your", (
            f"Expected unquoted `Your Name` to truncate to 'Your', got {truncated_name!r}"
        )

        run_git(["config", "--global", "user.name", "Your Name"], repo, env)
        unquoted_second = run_git(
            ["config", "--global", "user.name", "Course", "Student"], repo, env, check=False
        )
        assert unquoted_second.returncode == 0
        all_names = run_git(
            ["config", "--global", "--get-all", "user.name"], repo, env
        ).stdout.splitlines()
        assert all_names == ["Your Name", "Course"], (
            f"Expected multi-value user.name ['Your Name', 'Course'], got {all_names!r}"
        )

        multi_value_err = run_git(
            ["config", "--global", "user.name", "Course Student"], repo, env, check=False
        )
        assert multi_value_err.returncode == 5, (
            f"Expected exit 5 on multi-valued user.name, got {multi_value_err.returncode}"
        )
        assert "warning: user.name has multiple values" in multi_value_err.stderr

        three_words_err = run_git(
            ["config", "--global", "user.name", "Ada", "Lovelace", "Byron"],
            repo,
            env,
            check=False,
        )
        assert three_words_err.returncode == 129, (
            f"Expected exit 129 on 3 unquoted words, got {three_words_err.returncode}"
        )
        assert "error: no action specified" in three_words_err.stderr

        inline_c_err = run_git(
            ["-c", "user.name=Course", "Student", "status"], repo, env, check=False
        )
        assert inline_c_err.returncode == 1, (
            f"Expected exit 1 on unquoted -c user.name, got {inline_c_err.returncode}"
        )
        assert "git: 'Student' is not a git command." in inline_c_err.stderr

        # Reset and configure required Course Student identity cleanly in isolated global config.
        run_git(["config", "--global", "--unset-all", "user.name"], repo, env)
        run_git(["config", "--global", "user.email", "student@example.invalid"], repo, env)
        run_git(["config", "--global", "user.name", "Course Student"], repo, env)
        configured_name = run_git(["config", "--global", "user.name"], repo, env).stdout.strip()
        configured_email = run_git(["config", "--global", "user.email"], repo, env).stdout.strip()
        assert configured_name == "Course Student"
        assert configured_email == "student@example.invalid"
        results.append(
            (
                "Unquoted vs. quoted `git config --global user.name`",
                "unquoted truncates/multi-values (rc=5) or errors (rc=129); quoted saves 'Course Student'",
                f"unquoted={all_names!r}, rc={multi_value_err.returncode}/{three_words_err.returncode}; quoted={configured_name!r}",
            )
        )

        # 3. Create base commits A, B (+ branch topic at B), C on main.
        run_git(["commit", "-m", "Commit A: add notes.txt"], repo, env)
        commit_a = git_rev_parse(repo, env, "HEAD")

        with notes_path.open("a", encoding="utf-8") as handle:
            handle.write("beta\n")
        run_git(["add", "notes.txt"], repo, env)
        run_git(["commit", "-m", "Commit B: append beta"], repo, env)
        commit_b = git_rev_parse(repo, env, "HEAD")
        run_git(["branch", "topic", commit_b], repo, env)

        todo_path = repo / "todo.txt"
        todo_path.write_text("one\n", encoding="utf-8")
        run_git(["add", "todo.txt"], repo, env)
        run_git(["commit", "-m", "Commit C: add todo.txt"], repo, env)
        commit_c = git_rev_parse(repo, env, "HEAD")

        assert int(run_git(["rev-list", "--count", "main"], repo, env).stdout.strip()) == 3
        assert git_rev_parse(repo, env, "topic") == commit_b
        assert (
            run_git(["show", "-s", "--format=%an <%ae>", commit_c], repo, env).stdout.strip()
            == "Course Student <student@example.invalid>"
        )

        # 4. Exercise `"release notes.txt"` and `"sample data"` (unquoted failures vs. quoted + `--`).
        release_notes_path = repo / "release notes.txt"
        release_notes_path.write_text("v1\n", encoding="utf-8")
        sample_dir = repo / "sample data"
        sample_dir.mkdir()
        sample_item_path = sample_dir / "item.txt"
        sample_item_path.write_text("row1\n", encoding="utf-8")

        untracked_status = run_git(["status", "--porcelain"], repo, env).stdout
        assert untracked_status == '?? "release notes.txt"\n?? "sample data/"\n', (
            f"Unexpected untracked porcelain output: {untracked_status!r}"
        )

        add_release_fail = run_git(["add", "release", "notes.txt"], repo, env, check=False)
        assert add_release_fail.returncode == 128
        assert "fatal: pathspec 'release' did not match any files" in add_release_fail.stderr

        add_sample_fail = run_git(["add", "sample", "data"], repo, env, check=False)
        assert add_sample_fail.returncode == 128
        assert "fatal: pathspec 'sample' did not match any files" in add_sample_fail.stderr

        run_git(["add", "--", "release notes.txt", "sample data/"], repo, env)
        staged_status = run_git(["status", "--porcelain"], repo, env).stdout
        assert staged_status == 'A  "release notes.txt"\nA  "sample data/item.txt"\n', (
            f"Unexpected staged porcelain output: {staged_status!r}"
        )

        commit_unquoted_fail = run_git(
            ["commit", "-m", "Unquoted fail", "release", "notes.txt"], repo, env, check=False
        )
        assert commit_unquoted_fail.returncode == 1
        assert "error: pathspec 'release' did not match any file(s) known to git" in commit_unquoted_fail.stderr

        # Commit D: selectively commit ONLY "release notes.txt" using `--`.
        run_git(
            ["commit", "-m", "Commit D: add release notes", "--", "release notes.txt"],
            repo,
            env,
        )
        commit_d = git_rev_parse(repo, env, "HEAD")
        assert git_rev_parse(repo, env, "main^") == commit_c
        commit_d_files = run_git(
            ["diff-tree", "--no-commit-id", "--name-only", "-r", commit_d], repo, env
        ).stdout.splitlines()
        assert commit_d_files == ["release notes.txt"], (
            f"Expected only 'release notes.txt' in Commit D, got {commit_d_files!r}"
        )
        after_d_status = run_git(["status", "--porcelain"], repo, env).stdout
        assert after_d_status == 'A  "sample data/item.txt"\n', (
            f"Expected sample data still staged after Commit D, got {after_d_status!r}"
        )

        # Commit E: commit "sample data/" using `--`.
        run_git(["commit", "-m", "Commit E: add sample data", "--", "sample data/"], repo, env)
        commit_e = git_rev_parse(repo, env, "HEAD")
        assert git_rev_parse(repo, env, "main^") == commit_d
        commit_e_files = run_git(
            ["diff-tree", "--no-commit-id", "--name-only", "-r", commit_e], repo, env
        ).stdout.splitlines()
        assert commit_e_files == ["sample data/item.txt"], (
            f"Expected only 'sample data/item.txt' in Commit E, got {commit_e_files!r}"
        )
        tracked_files = run_git(["ls-files"], repo, env).stdout.splitlines()
        assert tracked_files == [
            "notes.txt",
            "release notes.txt",
            "sample data/item.txt",
            "todo.txt",
        ], f"Unexpected tracked files: {tracked_files!r}"
        assert run_git(["status", "--porcelain"], repo, env).stdout == ""
        results.append(
            (
                "Quoted spaces + `--` selective commits (`release notes.txt`, `sample data/`)",
                "unquoted fails (rc=128/1); Commit D=['release notes.txt'], Commit E=['sample data/item.txt']",
                f"unquoted rc={add_release_fail.returncode}/{commit_unquoted_fail.returncode}; D={commit_d_files}, E={commit_e_files}",
            )
        )

        # 5. `--` for option-like pathspec (`-m`) and filename vs. revision ambiguity (`topic` & deleted path).
        dash_file = repo / "-m"
        dash_file.write_text("dash-prefixed path\n", encoding="utf-8")
        run_git(["add", "--", "-m"], repo, env)
        dash_commit_fail = run_git(["commit", "-m", "Commit F: add -m", "-m"], repo, env, check=False)
        assert dash_commit_fail.returncode == 129
        assert "error: switch `m' requires a value" in dash_commit_fail.stderr
        run_git(["commit", "-m", "Commit F: add -m", "--", "-m"], repo, env)
        commit_f = git_rev_parse(repo, env, "HEAD")

        topic_file = repo / "topic"
        topic_file.write_text("file named topic\n", encoding="utf-8")
        run_git(["add", "--", "topic"], repo, env)
        run_git(["commit", "-m", "Commit G: add file named topic", "--", "topic"], repo, env)
        commit_g = git_rev_parse(repo, env, "HEAD")

        ambiguous_topic = run_git(["log", "--oneline", "topic"], repo, env, check=False)
        assert ambiguous_topic.returncode == 128
        assert "fatal: ambiguous argument 'topic': both revision and filename" in ambiguous_topic.stderr

        topic_rev_log = run_git(["log", "--format=%H", "topic", "--"], repo, env).stdout.splitlines()
        assert topic_rev_log == [commit_b, commit_a], (
            f"Expected branch topic log [{commit_b}, {commit_a}], got {topic_rev_log!r}"
        )
        topic_path_log = run_git(["log", "--format=%H", "--", "topic"], repo, env).stdout.splitlines()
        assert topic_path_log == [commit_g], (
            f"Expected file topic log [{commit_g}], got {topic_path_log!r}"
        )

        # Remove "release notes.txt" to demonstrate unknown-revision vs. missing-path ambiguity without `--`.
        run_git(["rm", "--", "release notes.txt"], repo, env)
        run_git(["commit", "-m", "Commit H: remove release notes", "--", "release notes.txt"], repo, env)
        commit_h = git_rev_parse(repo, env, "HEAD")

        deleted_no_sep = run_git(["log", "--oneline", "release notes.txt"], repo, env, check=False)
        assert deleted_no_sep.returncode == 128
        assert (
            "fatal: ambiguous argument 'release notes.txt': unknown revision or path not in the working tree."
            in deleted_no_sep.stderr
        )
        deleted_with_sep = run_git(
            ["log", "--format=%H", "--", "release notes.txt"], repo, env
        ).stdout.splitlines()
        assert deleted_with_sep == [commit_h, commit_d], (
            f"Expected deleted path history [{commit_h}, {commit_d}], got {deleted_with_sep!r}"
        )
        results.append(
            (
                "`--` disambiguation (`-m`, `topic` ref/file, deleted `release notes.txt`)",
                "without `--` fails (rc=129/128); with `--` resolves exact commits",
                f"-m rc={dash_commit_fail.returncode}->{commit_f[:7]}; topic rc={ambiguous_topic.returncode}->rev:{commit_b[:7]}/path:{commit_g[:7]}; deleted rc={deleted_no_sep.returncode}->[{commit_h[:7]},{commit_d[:7]}]",
            )
        )

        # 6. Push to bare local remote via file:// URL and verify from a fresh clone.
        bare_uri = bare_repo.as_uri()
        run_git(["remote", "add", "origin", bare_uri], repo, env)
        run_git(["push", "-u", "origin", "main"], repo, env)
        run_git(["push", "origin", "topic"], repo, env)

        run_git(["clone", bare_uri, str(verify_clone)], tmp_path, env)
        assert git_rev_parse(verify_clone, env, "origin/main") == commit_h
        assert git_rev_parse(verify_clone, env, "origin/topic") == commit_b
        assert (
            run_git(["show", f"{commit_e}:release notes.txt"], verify_clone, env).stdout
            == "v1\n"
        )
        assert (
            run_git(["show", f"{commit_e}:sample data/item.txt"], verify_clone, env).stdout
            == "row1\n"
        )
        assert (
            run_git(["show", "-s", "--format=%an <%ae>", commit_e], verify_clone, env).stdout.strip()
            == "Course Student <student@example.invalid>"
        )
        results.append(
            (
                "`file://` bare remote push & clone verification",
                f"origin/main={commit_h[:7]}, origin/topic={commit_b[:7]}, spaced paths & author intact",
                f"origin/main={git_rev_parse(verify_clone, env, 'origin/main')[:7]}, origin/topic={git_rev_parse(verify_clone, env, 'origin/topic')[:7]}, author='Course Student <student@example.invalid>'",
            )
        )

        git_ver = run_git(["--version"], repo, env).stdout.strip()
        py_ver = f"Python {sys.version.split()[0]}"
        print("=== R03-T005 Paths and Quoting Verification Summary ===")
        print(f"Tool versions : {git_ver} | {py_ver}")
        print(f"Bare remote   : {bare_uri}")
        print("Captured dynamic commit IDs:")
        for label, cid in [
            ("Commit A (notes.txt alpha)", commit_a),
            ("Commit B (notes.txt beta, topic)", commit_b),
            ("Commit C (todo.txt one)", commit_c),
            ("Commit D (release notes.txt)", commit_d),
            ("Commit E (sample data/item.txt)", commit_e),
            ("Commit F (-m)", commit_f),
            ("Commit G (file named topic)", commit_g),
            ("Commit H (remove release notes.txt)", commit_h),
        ]:
            print(f"  - {label:36s}: {cid}")
        print("Expected vs. Actual:")
        for label, expected, actual in results:
            print(f"  [PASS] {label}")
            print(f"         expected: {expected}")
            print(f"         actual  : {actual}")
        print("RESULT: PASS (all assertions succeeded)")
        return 0


def main() -> int:
    try:
        return verify_workflow()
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
