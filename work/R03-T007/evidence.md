# R03-T007 Verification Evidence

## Commands Executed

```bash
python3 work/R03-T007/check.py --json-out work/R03-T007/results.json
python3 work/R03-T007/check.py
```

- **Exit code:** `0`
- **Assertions passed:** `37/37`
- **Result:** `PASS`
- **Structured JSON evidence:** `work/R03-T007/results.json`

## Tool Versions

- `git --version`: `git version 2.54.0 (Apple Git-157)`
- `python3 --version`: `Python 3.15.2`

## Inputs

- **Repository isolation:** Temporary directory via `tempfile.TemporaryDirectory()`, with isolated Git config (`GIT_CONFIG_NOSYSTEM=1`, `GIT_CONFIG_SYSTEM=/dev/null`, `GIT_CONFIG_GLOBAL=<temp_home>/.gitconfig`, `GIT_TERMINAL_PROMPT=0`, and local `user.name`, `user.email`, `commit.gpgsign=false`).
- **Initial branch:** `main` (`git init -b main`)
- **Author:** `Course Student <student@example.invalid>`
- **Commits and branches (all object IDs captured dynamically via `git rev-parse`; commit SHA-1 values vary across runs due to commit timestamps, while tree hashes remain deterministic; values below are from the `results.json` run):**
  - **Commit A:** `74da1773d94095b9d475c5dfdfe57a2358b0292f` (`tree`: `cc2ee81bf7d0a4bce166ed405d146622b745ee3f`) — creates `notes.txt` with `"alpha\n"`
  - **Commit B:** `c9940658367d4cacc24dda51d9b437df8eafd6f4` (`tree`: `f85b72cccab2aab0cfca333f78ab1ff302be5f7b`) — appends `"beta\n"` to `notes.txt`; branch `topic` created at `B`
  - **Commit C:** `e001eb3d1f9e99d51b057f2aebf5a526a6a192c3` (`tree`: `70d571a7a75867c09d38254b1252d5e2402adaa6`) — adds `todo.txt` with `"one\n"` on `main` (`HEAD` on `main` at `C`, `topic` at `B`, `feature` absent)

## Expected vs. Actual Results

### Preparation Steps (`git reset HEAD~ --soft` and `git stash`)

| Step / Check | Expected | Actual | Status |
| --- | --- | --- | --- |
| `git reset HEAD~ --soft` exit code | `0` | `0` | PASS |
| `refs/heads/main` after reset | Commit `B` (`c994065...`) | `c9940658367d4cacc24dda51d9b437df8eafd6f4` | PASS |
| `git diff --cached --name-only` after reset | `todo.txt` | `todo.txt` | PASS |
| Working tree `todo.txt` after reset | `"one\n"` | `"one\n"` | PASS |
| `git stash` exit code | `0` | `0` | PASS |
| `refs/stash` after stash | Exists | Exists (`fb61457ea038455fdea1a4ca5c5360bef6d354dc`) | PASS |
| `git status --porcelain` after stash | `""` (empty) | `""` (empty) | PASS |
| Working tree `todo.txt` after stash | Absent (`False`) | Absent (`False`) | PASS |

### Failing Case (`git checkout feature`)

| Check | Expected | Actual | Status |
| --- | --- | --- | --- |
| Exit code | Non-zero (`!= 0`) | `1` | PASS |
| `stderr` | Non-empty diagnostic (not matched byte-for-byte in assertions) | Non-empty (`error: pathspec 'feature' did not match any file(s) known to git`) | PASS |
| `HEAD` symbolic ref & OID | `refs/heads/main` at `B` (`c994065...`) | `refs/heads/main` at `c9940658367d4cacc24dda51d9b437df8eafd6f4` | PASS |
| `refs/heads/feature` | Does not exist (`False`) | Does not exist (`False`) | PASS |
| `refs/stash` | Still present (`fb61457...`) | Still present (`fb61457ea038455fdea1a4ca5c5360bef6d354dc`) | PASS |
| `refs/heads/topic` | Untouched at `B` (`c994065...`) | `c9940658367d4cacc24dda51d9b437df8eafd6f4` | PASS |

### Repaired Case (`git checkout -b feature`, `git stash pop`, `git add .`, `git commit -m "Move todo.txt to feature"`)

| Check | Expected | Actual | Status |
| --- | --- | --- | --- |
| All 4 repaired commands exit code | `0` for all 4 | `0` for all 4 | PASS |
| `HEAD` symbolic ref | `refs/heads/feature` | `refs/heads/feature` (`cd7487bbf5e3daadfd49ba401507d2d309e475fa`) | PASS |
| `feature`'s parent | Commit `B` (`c994065...`) | `c9940658367d4cacc24dda51d9b437df8eafd6f4` | PASS |
| `feature^{tree} == C^{tree}` | `70d571a7a75867c09d38254b1252d5e2402adaa6` | `70d571a7a75867c09d38254b1252d5e2402adaa6` | PASS |
| Working tree `todo.txt` | Exists with `"one\n"` | Exists with `"one\n"` | PASS |
| `refs/heads/main` | Stays at `B` (`c994065...`), no `todo.txt` in tree | `c9940658367d4cacc24dda51d9b437df8eafd6f4` (`main^{tree}=f85b72c...`, `todo.txt` absent) | PASS |
| `refs/heads/topic` | Stays untouched at `B` (`c994065...`) | `c9940658367d4cacc24dda51d9b437df8eafd6f4` | PASS |
| `git status --porcelain` | `""` (empty) | `""` (empty) | PASS |
| `refs/stash` | No longer exists (`False`) | Does not exist (`False`) | PASS |

## Ref, Tree, and Stash Snapshots

| Checkpoint | `HEAD` | `refs/heads/main` | `refs/heads/topic` | `refs/heads/feature` | `refs/stash` | `HEAD^{tree}` | Working Tree Files |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Initial (`A -> B -> C`) | `refs/heads/main` -> `e001eb3` | `e001eb3` | `c994065` | _(absent)_ | _(absent)_ | `70d571a` | `notes.txt`, `todo.txt` |
| After `git reset HEAD~ --soft` | `refs/heads/main` -> `c994065` | `c994065` | `c994065` | _(absent)_ | _(absent)_ | `f85b72c` | `notes.txt`, `todo.txt` |
| After `git stash` | `refs/heads/main` -> `c994065` | `c994065` | `c994065` | _(absent)_ | `fb61457` | `f85b72c` | `notes.txt` |
| After failing `git checkout feature` | `refs/heads/main` -> `c994065` | `c994065` | `c994065` | _(absent)_ | `fb61457` | `f85b72c` | `notes.txt` |
| After repaired workflow | `refs/heads/feature` -> `cd7487b` | `c994065` | `c994065` | `cd7487b` | _(absent)_ | `70d571a` | `notes.txt`, `todo.txt` |
