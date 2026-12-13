# R03-T009 Verification Evidence

## Commands Executed

```bash
python3 work/R03-T009/check.py --json-out work/R03-T009/results.json
python3 work/R03-T009/check.py
```

- **Exit code:** `0`
- **Assertions passed:** `31/31`
- **Result:** `PASS`
- **Structured JSON evidence:** `work/R03-T009/results.json`

## Tool Versions

- `git --version`: `git version 2.54.0 (Apple Git-157)`
- `python3 --version`: `Python 3.15.2`

## Inputs

- **Isolation:** `tempfile.TemporaryDirectory()` with isolated Git config (`GIT_CONFIG_NOSYSTEM=1`, `GIT_CONFIG_SYSTEM=/dev/null`, `GIT_CONFIG_GLOBAL=/dev/null`, temporary `HOME`, `XDG_CONFIG_HOME`, `GIT_TERMINAL_PROMPT=0`) and author configured strictly via `git config --local`.
- **Author (`--local`):** `Course Student <student@example.invalid>`
- **Repositories & remotes (`file://` URLs):**
  - `upstream.git`: bare repository initialized on `main` at Commit `C`
  - `origin.git`: bare fork repository initialized with `main` at `B` and `topic` at `B`
  - `local`: cloned from `origin.git` with `main` at `B`, `topic` at `B`, `HEAD` initially checked out on `topic`, and no `upstream` remote configured yet
- **Commits captured dynamically via `git rev-parse` (commit hashes vary across runs due to timestamps; values below match `work/R03-T009/results.json`):**
  - **Commit A:** `6c95433eabc3d3bd3585f3e4f06f65fe3159fbbd` — creates `notes.txt` with `"alpha\n"`
  - **Commit B:** `ba541f6c63d33d0b490b011744e98584008a035d` — appends `"beta\n"` to `notes.txt`; `origin` `main` and `topic` start at `B`
  - **Commit C:** `7c509a61cadb038d2b76ad57a41937c2ee43cb5b` — adds `todo.txt` with `"one\n"` on `upstream/main`

## Prerequisite & State Assertions (Expected vs. Actual)

| Category | Assertion | Expected | Actual | Status |
| --- | --- | --- | --- | --- |
| Repo & Remote | `git rev-parse --is-inside-work-tree` | `"true"` | `"true"` | PASS |
| Repo & Remote | `git remote get-url origin` | `file://.../origin.git` | `file://.../origin.git` | PASS |
| Repo & Remote | `git remote get-url upstream` (before add) | Non-zero exit (`True`) | Non-zero exit (`True`) | PASS |
| Local Config | `git config --local user.name` | `"Course Student"` | `"Course Student"` | PASS |
| Local Config | `git config --local user.email` | `"student@example.invalid"` | `"student@example.invalid"` | PASS |
| Local Config | `git config --list --global` (isolated) | `""` (empty) | `""` (empty) | PASS |
| Branch & Worktree | Initial `git status` first line | `"On branch topic"` | `"On branch topic"` | PASS |
| Branch & Worktree | Initial `HEAD` symbolic ref | `"refs/heads/topic"` | `"refs/heads/topic"` | PASS |
| Branch & Worktree | Initial `refs/heads/main` / `refs/heads/topic` | `ba541f6...` / `ba541f6...` | `ba541f6...` / `ba541f6...` | PASS |
| Branch & Worktree | `git diff --cached --name-only` & `git status --porcelain` | `""` / `""` | `""` / `""` | PASS |
| Dirty-Index Probe | Staging `dirty_probe.txt`: `diff --cached --name-only` / `status --porcelain` | `"dirty_probe.txt"` / `"A  dirty_probe.txt"` | `"dirty_probe.txt"` / `"A  dirty_probe.txt"` | PASS |
| Dirty-Index Probe | After `git reset -- dirty_probe.txt` + unlink | `""` / `""` | `""` / `""` | PASS |
| Guide Step 1 (`git checkout main`) | `HEAD` symbolic ref & OID | `refs/heads/main` at `B` (`ba541f6...`) | `refs/heads/main` at `B` (`ba541f6...`) | PASS |
| Guide Step 2 (`git remote add upstream ...`) | `git remote get-url upstream` | `file://.../upstream.git` | `file://.../upstream.git` | PASS |
| Guide Step 3 (`git fetch upstream`) | `refs/remotes/upstream/main` | `C` (`7c509a6...`) | `C` (`7c509a6...`) | PASS |
| Guide Step 4 (`git rebase upstream/main`) | `refs/heads/main` | `C` (`7c509a6...`) | `C` (`7c509a6...`) | PASS |
| Guide Step 4 (`git rebase upstream/main`) | `notes.txt` & `todo.txt` | `"alpha\nbeta\n"` & `"one\n"` | `"alpha\nbeta\n"` & `"one\n"` | PASS |
| Guide Step 4 (`git rebase upstream/main`) | `refs/heads/topic` & `git status --porcelain` | `B` (`ba541f6...`) & `""` | `B` (`ba541f6...`) & `""` | PASS |
| Guide Step 5 (`git push origin main`) | Bare `origin.git` `refs/heads/main` & `refs/heads/topic` | `C` (`7c509a6...`) & `B` (`ba541f6...`) | `C` (`7c509a6...`) & `B` (`ba541f6...`) | PASS |
| Guide Step 5 (`git push origin main`) | Local `refs/remotes/origin/main` | `C` (`7c509a6...`) | `C` (`7c509a6...`) | PASS |
| Doc Integrity | Required anchors in `keeping-your-fork-synced-with-this-repository.md` | `missing_anchors = []` (`16/16` present) | `[]` (`16/16` present) | PASS |

## Global `~/.gitconfig` Untouched Proof

- **Path:** `/Users/sardarsingh/.gitconfig`
- **Before run:** `exists = True`, `sha256 = 811dbcbe56b0175b3094d923077739b088ce063675d6adb6026801ea2a437b38`
- **After run:** `exists = True`, `sha256 = 811dbcbe56b0175b3094d923077739b088ce063675d6adb6026801ea2a437b38`
- **Result:** Identical before and after (`untouched = True`)

## Final Ref Snapshots

- **Local repository (`local`):**
  - `refs/heads/main`: `7c509a61cadb038d2b76ad57a41937c2ee43cb5b`
  - `refs/heads/topic`: `ba541f6c63d33d0b490b011744e98584008a035d`
  - `refs/remotes/origin/main`: `7c509a61cadb038d2b76ad57a41937c2ee43cb5b`
  - `refs/remotes/origin/topic`: `ba541f6c63d33d0b490b011744e98584008a035d`
  - `refs/remotes/upstream/main`: `7c509a61cadb038d2b76ad57a41937c2ee43cb5b`
- **Bare fork (`origin.git`):**
  - `refs/heads/main`: `7c509a61cadb038d2b76ad57a41937c2ee43cb5b`
  - `refs/heads/topic`: `ba541f6c63d33d0b490b011744e98584008a035d`
- **Bare upstream (`upstream.git`):**
  - `refs/heads/main`: `7c509a61cadb038d2b76ad57a41937c2ee43cb5b`
