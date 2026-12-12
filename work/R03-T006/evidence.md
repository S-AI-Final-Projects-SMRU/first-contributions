# R03-T006 Verification Evidence

## Commands Executed

```bash
python3 work/R03-T006/check.py --results-json work/R03-T006/results.json
python3 work/R03-T006/check.py
```

- **Exit code:** `0`
- **Result:** `PASS`

## Tool Versions

- `git --version`: `git version 2.54.0 (Apple Git-157)`
- `python3 --version`: `Python 3.15.2`

## Inputs

- **Temporary workspace:** `tempfile.TemporaryDirectory()` with isolated `HOME`, `GIT_CONFIG_GLOBAL`, `GIT_CONFIG_NOSYSTEM=1`, `GIT_TERMINAL_PROMPT=0`, and `LC_ALL=C`.
- **Bare upstream remote:** `upstream.git` initialized with `git init --bare -b main`, accessed via `file:///private/var/folders/fb/2c_whdv14b1bc0ftff8g24qm0000gn/T/tmplwm4zr1m/upstream.git`.
- **Author:** `Course Student <student@example.invalid>`
- **Commits & initial repository state:**
  - **Commit A:** created `notes.txt` with `"alpha\n"` (`2c43ad4d8d9c10164bec5707fc8ea812272f1a44`)
  - **Commit B:** appended `"beta\n"` to `notes.txt` (`be645fbc52b959a7223cd7762bc1c4dfe276b4c5`)
  - **Commit C:** created `todo.txt` with `"one\n"` (`b68c804677ef4f550fb3e83580386e0904a02f56`, tree `70d571a7a75867c09d38254b1252d5e2402adaa6`)
  - **Local working repos (`repo_rebase`, `repo_pull_merge`):** initialized from Commit B with `main` at `B`, `topic` at `B`, and `HEAD` checked out on `topic`.
- **Setup anchors executed in both repos:** `git status` -> `git checkout main` -> `git remote add upstream file://<path-to-upstream.git>`
- **Workflows compared:**
  - **`repo_rebase`:** `git fetch upstream` followed by `git rebase upstream/main`
  - **`repo_pull_merge`:** `git pull --no-ff --no-edit upstream main` (created merge commit `M` = `76eb486270e24420b7852801bb136136f7d87872`)

## Expected vs. Actual Results

| Assertion | Expected | Actual | Status |
| --- | --- | --- | --- |
| Guide setup anchors (`git status`, `git checkout main`, `git remote add upstream`) | `topic` clean initially; `HEAD` -> `refs/heads/main` @ `be645fbc52b959a7223cd7762bc1c4dfe276b4c5`; `upstream` configured to `file://` URL | Matched in both `repo_rebase` and `repo_pull_merge` | PASS |
| `repo_rebase` ref/commit & parent | `refs/heads/main == C == refs/remotes/upstream/main` (`b68c804677ef4f550fb3e83580386e0904a02f56`), 1 parent `[B]` (`be645fbc52b959a7223cd7762bc1c4dfe276b4c5`) | `refs/heads/main == refs/remotes/upstream/main == b68c804677ef4f550fb3e83580386e0904a02f56`; `main_parents == ['be645fbc52b959a7223cd7762bc1c4dfe276b4c5']` | PASS |
| `repo_pull_merge` ref/commit & parents | `refs/heads/main == M != C`, `refs/remotes/upstream/main == C`, 2 parents `[B, C]` | `refs/heads/main == 76eb486270e24420b7852801bb136136f7d87872 != b68c804677ef4f550fb3e83580386e0904a02f56`; `main_parents == ['be645fbc52b959a7223cd7762bc1c4dfe276b4c5', 'b68c804677ef4f550fb3e83580386e0904a02f56']` | PASS |
| Ahead/behind count (`git rev-list --left-right --count upstream/main...main`) | `0\t0` in `repo_rebase` vs. `0\t1` in `repo_pull_merge` | `repo_rebase`: `0\t0`; `repo_pull_merge`: `0\t1` | PASS |
| Tree, worktree, index, file contents, and `topic` ref | `main^{tree} == 70d571a7a75867c09d38254b1252d5e2402adaa6`, `notes.txt == "alpha\nbeta\n"`, `todo.txt == "one\n"`, empty `git status --porcelain`, `refs/heads/topic == B` | Identical `main^{tree}`, file contents, empty `git status --porcelain`, empty staged/worktree diffs, and `refs/heads/topic == be645fbc52b959a7223cd7762bc1c4dfe276b4c5` in both repos | PASS |

## Captured Ref, Tree, and Status Outputs

| Metric | `repo_rebase` | `repo_pull_merge` |
| --- | --- | --- |
| `git symbolic-ref HEAD` | `refs/heads/main` | `refs/heads/main` |
| `git rev-parse refs/heads/main` | `b68c804677ef4f550fb3e83580386e0904a02f56` | `76eb486270e24420b7852801bb136136f7d87872` |
| `git rev-parse refs/remotes/upstream/main` | `b68c804677ef4f550fb3e83580386e0904a02f56` | `b68c804677ef4f550fb3e83580386e0904a02f56` |
| `git rev-list --parents -n 1 main` (parents) | `['be645fbc52b959a7223cd7762bc1c4dfe276b4c5']` | `['be645fbc52b959a7223cd7762bc1c4dfe276b4c5', 'b68c804677ef4f550fb3e83580386e0904a02f56']` |
| `git rev-list --left-right --count upstream/main...main` | `0\t0` | `0\t1` |
| `git rev-parse main^{tree}` | `70d571a7a75867c09d38254b1252d5e2402adaa6` | `70d571a7a75867c09d38254b1252d5e2402adaa6` |
| `git rev-parse refs/heads/topic` | `be645fbc52b959a7223cd7762bc1c4dfe276b4c5` | `be645fbc52b959a7223cd7762bc1c4dfe276b4c5` |
| `git status --porcelain` | `""` (clean) | `""` (clean) |
| `notes.txt` | `"alpha\nbeta\n"` | `"alpha\nbeta\n"` |
| `todo.txt` | `"one\n"` | `"one\n"` |

## Observed `git log --oneline --graph --decorate --all`

**`repo_rebase` (`git fetch upstream` + `git rebase upstream/main`):**

```text
* b68c804 (HEAD -> main, upstream/main, upstream/HEAD) Commit C: add todo.txt
* be645fb (topic) Commit B: append beta to notes.txt
* 2c43ad4 Commit A: add notes.txt
```

**`repo_pull_merge` (`git pull --no-ff --no-edit upstream main`):**

```text
*   76eb486 (HEAD -> main) Merge branch 'main' of file:///private/var/folders/fb/2c_whdv14b1bc0ftff8g24qm0000gn/T/tmplwm4zr1m/upstream
|\  
| * b68c804 (upstream/main) Commit C: add todo.txt
|/  
* be645fb (topic) Commit B: append beta to notes.txt
* 2c43ad4 Commit A: add notes.txt
```
