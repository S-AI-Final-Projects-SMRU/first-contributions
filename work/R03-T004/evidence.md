# R03-T004 Verification Evidence

## Command Executed

```bash
python3 work/R03-T004/check.py
```

- **Exit code:** `0`
- **Result:** `PASS`

## Tool Versions

- `git --version`: `git version 2.54.0 (Apple Git-157)`
- `python3 --version`: `Python 3.15.2`

## Inputs

- **Temporary repositories:** Two `tempfile.TemporaryDirectory()` subdirectories:
  - Bare remote repository (`remote.git`) initialized with `git init --bare -b main` and referenced via `file://` URL (`origin`)
  - Local repository (`local`) initialized with `git init -b main`
- **Author:** `Course Student <student@example.invalid>`
- **Initial commits and branches (hashes captured dynamically via `git rev-parse`; exact SHA-1 values vary across runs due to commit timestamps):**
  - **Commit A:** created `notes.txt` with `"alpha\n"` (`48494a5e894f8de2f1e46d171fcce69930ee23f3`)
  - **Commit B:** appended `"beta\n"` to `notes.txt`, created branch `topic` at `B` (`ad2ec77f4b9b8a90552ee5ac1f1abc538c9c88a8`)
  - **Commit C:** created `todo.txt` with `"one\n"` on `main` (`d28866cebd530499b88a8110014f2219b9f1fbfc`)
  - **Remote push:** `git push origin main topic` (`origin` `refs/heads/main` -> `d28866c...`, `refs/heads/topic` -> `ad2ec77...`)
  - **Commit D (Phase 3):** unmerged local commit on `topic` adding `draft.txt` with `"wip\n"` (`7f28e5c4d180df955c260e11104dcac56e4d162a`)

## Expected vs. Actual Results

| Check | Expected | Actual | Status |
| --- | --- | --- | --- |
| On `topic`: `git branch --delete topic` | Exit non-zero (`cannot delete branch 'topic'`) | `rc=1` (`error: cannot delete branch 'topic' used by worktree at ...`) | PASS |
| On `topic`: `git branch --delete --force topic` | Exit non-zero (`cannot delete branch 'topic'`) | `rc=1` (`error: cannot delete branch 'topic' used by worktree at ...`) | PASS |
| On `topic`: `git branch -D topic` | Exit non-zero (`cannot delete branch 'topic'`) | `rc=1` (`error: cannot delete branch 'topic' used by worktree at ...`) | PASS |
| On `topic`: `git branch --delete main` | Exit non-zero (`not fully merged` into `topic`) | `rc=1` (`error: the branch 'main' is not fully merged`) | PASS |
| On `main`: `git branch --delete topic` (merged at B) | `rc=0`, `refs/heads/topic` deleted | `rc=0`, `deleted=True` | PASS |
| On `main`: `git branch --delete topic` (unmerged at D) | Exit non-zero (`not fully merged`), `refs/heads/topic` stays at D | `rc=1`, `refs/heads/topic=7f28e5c` | PASS |
| On `main`: `git branch --delete --force topic` (unmerged at D) | `rc=0`, `refs/heads/topic` deleted | `rc=0`, `deleted=True` | PASS |
| On `main`: `git branch -D topic` (unmerged at D) | `rc=0`, `refs/heads/topic` deleted | `rc=0`, `deleted=True` | PASS |
| Local refs preserved (`refs/heads/main`, `refs/remotes/origin/*`) | `main=d28866c`, `origin/main=d28866c`, `origin/topic=ad2ec77` | `main=d28866c`, `origin/main=d28866c`, `origin/topic=ad2ec77` | PASS |
| Bare remote refs untouched (`origin` `refs/heads/*`) | `main=d28866c`, `topic=ad2ec77` | `main=d28866c`, `topic=ad2ec77` | PASS |

## Observed `git show-ref` After Local Branch Deletion

**Local repository (`local`):**

```text
d28866cebd530499b88a8110014f2219b9f1fbfc refs/heads/main
d28866cebd530499b88a8110014f2219b9f1fbfc refs/remotes/origin/main
ad2ec77f4b9b8a90552ee5ac1f1abc538c9c88a8 refs/remotes/origin/topic
```

**Bare remote repository (`remote.git`):**

```text
d28866cebd530499b88a8110014f2219b9f1fbfc refs/heads/main
ad2ec77f4b9b8a90552ee5ac1f1abc538c9c88a8 refs/heads/topic
```
