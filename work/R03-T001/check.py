import json
import subprocess
import sys
import tempfile
from pathlib import Path

def run(cmd, cwd):
    return subprocess.run(cmd, cwd=cwd, text=True, capture_output=True, check=True)

def run_scenario(tmp_dir):
    repo = Path(tmp_dir) / "repo"
    repo.mkdir()

    # 1. Initialize repo and author
    run(["git", "init", "-b", "main"], repo)
    run(["git", "config", "user.name", "Course Student"], repo)
    run(["git", "config", "user.email", "student@example.invalid"], repo)

    # 2. Commit A: notes.txt with "alpha\n"
    (repo / "notes.txt").write_text("alpha\n")
    run(["git", "add", "notes.txt"], repo)
    run(["git", "commit", "-m", "Commit A: add notes.txt"], repo)
    commit_a = run(["git", "rev-parse", "HEAD"], repo).stdout.strip()

    # 3. Commit B: append "beta\n" to notes.txt + create branch topic at B
    with (repo / "notes.txt").open("a") as f:
        f.write("beta\n")
    run(["git", "add", "notes.txt"], repo)
    run(["git", "commit", "-m", "Commit B: append beta"], repo)
    commit_b = run(["git", "rev-parse", "HEAD"], repo).stdout.strip()
    run(["git", "branch", "topic", commit_b], repo)

    # 4. Commit C: add todo.txt with "one\n"
    (repo / "todo.txt").write_text("one\n")
    run(["git", "add", "todo.txt"], repo)
    run(["git", "commit", "-m", "Commit C: add todo.txt"], repo)
    commit_c = run(["git", "rev-parse", "HEAD"], repo).stdout.strip()

    # 5. Execute git reset --soft HEAD~1 (undo Commit C, keep todo.txt staged)
    run(["git", "reset", "--soft", "HEAD~1"], repo)

    # Capture actual state
    head_after = run(["git", "rev-parse", "HEAD"], repo).stdout.strip()
    topic_ref = run(["git", "rev-parse", "topic"], repo).stdout.strip()
    status_short = run(["git", "status", "--short"], repo).stdout.strip()
    notes_content = (repo / "notes.txt").read_text()
    todo_content = (repo / "todo.txt").read_text()

    # Assertions (3+ meaningful Git state facts)
    assert head_after == commit_b, f"Expected HEAD at {commit_b}, got {head_after}"
    assert topic_ref == commit_b, f"Expected topic at {commit_b}, got {topic_ref}"
    assert status_short == "A  todo.txt", f"Expected staged todo.txt, got '{status_short}'"
    assert notes_content == "alpha\nbeta\n", f"Unexpected notes.txt: {notes_content!r}"
    assert todo_content == "one\n", f"Unexpected todo.txt: {todo_content!r}"

    return {
        "commits": {"A": commit_a, "B": commit_b, "C": commit_c},
        "expected": {
            "head_matches_B": True,
            "topic_matches_B": True,
            "status_short": "A  todo.txt",
            "notes_txt": "alpha\nbeta\n",
            "todo_txt": "one\n",
        },
        "actual": {
            "head_matches_B": head_after == commit_b,
            "topic_matches_B": topic_ref == commit_b,
            "status_short": status_short,
            "notes_txt": notes_content,
            "todo_txt": todo_content,
        },
    }

def main():
    results = []
    # Run twice in separate temporary directories to prove reproducibility
    for run_id in (1, 2):
        with tempfile.TemporaryDirectory() as tmp:
            res = run_scenario(tmp)
            results.append({"run": run_id, **res})

    evidence = {
        "tool_versions": {
            "git": subprocess.run(["git", "--version"], text=True, capture_output=True, check=True).stdout.strip(),
            "python": sys.version.split()[0],
        },
        "runs": results,
        "status": "PASS",
    }

    out_path = Path("work/R03-T001/evidence.json")
    out_path.write_text(json.dumps(evidence, indent=2) + "\n")
    print("All assertions passed across 2 independent runs. Saved:", out_path)

if __name__ == "__main__":
    main()