# R03-T010 Verification Evidence

## Commands Executed

```bash
python3 work/R03-T010/check.py --json-out work/R03-T010/results.json
python3 work/R03-T010/check.py
```

- **Exit code:** `0`
- **Assertions passed:** `40/40`
- **Result:** `PASS`
- **Structured JSON evidence:** `work/R03-T010/results.json`

## Tool Versions

- `git --version`: `git version 2.54.0 (Apple Git-157)`
- `python3 --version`: `Python 3.15.2`

## Inputs

- **Isolation:** `tempfile.TemporaryDirectory()` with isolated Git config (`GIT_CONFIG_NOSYSTEM=1`, `GIT_CONFIG_SYSTEM=/dev/null`, temporary `HOME`, `XDG_CONFIG_HOME`, empty `GIT_CONFIG_GLOBAL`, `GIT_TERMINAL_PROMPT=0`) and local `user.name`, `user.email`, `commit.gpgsign=false`.
- **Author:** `Course Student <student@example.invalid>`
- **Repositories:** Local bare remote `origin.git` (`git init --bare -b main`) connected via `file://` URL as `origin`, and temporary working repo `local` (`git init -b main`).
- **Commits captured dynamically via `git rev-parse` (commit hashes vary across runs due to timestamps; tree hash is deterministic; values below match `work/R03-T010/results.json`):**
  - **Commit A:** `19c01718845b1a2a95627e1f8a0676cfee175e0a` — creates `notes.txt` with `"alpha\n"`
  - **Commit B:** `4e75099c62d47805aa782bcf3e9a3c7b63fd5d2d` — appends `"beta\n"` to `notes.txt`; branch `topic` created at `B`
  - **Commit C:** `b6fe180f580279e4240ac8a39eef3939e267e368` (`tree`: `70d571a7a75867c09d38254b1252d5e2402adaa6`) — adds `todo.txt` with `"one\n"` on `main` (`main` and `topic` pushed to `origin`, `HEAD` on `main` at `C`)

## Expected vs. Actual Results

### 1. Initial State

| Check | Expected | Actual | Status |
| --- | --- | --- | --- |
| `HEAD` symbolic ref & OID | `refs/heads/main` at `C` (`b6fe180...`) | `refs/heads/main` at `C` (`b6fe180...`) | PASS |
| `refs/heads/topic` | `B` (`4e75099...`) | `B` (`4e75099...`) | PASS |
| `refs/heads/develop` / `refs/remotes/origin/develop` | Absent (`False`) | Absent (`False`) | PASS |
| Bare `origin.git` `main` / `topic` / `develop` | `C` / `B` / Absent (`False`) | `C` / `B` / Absent (`False`) | PASS |
| `git status --porcelain` | `""` (empty) | `""` (empty) | PASS |

### 2. After `git branch develop`

| Check | Expected | Actual | Status |
| --- | --- | --- | --- |
| Exit code | `0` | `0` | PASS |
| `refs/heads/develop` | `C` (`b6fe180...`) == `refs/heads/main` | `b6fe180f580279e4240ac8a39eef3939e267e368` | PASS |
| `develop^{tree} == C^{tree}` | `70d571a7a75867c09d38254b1252d5e2402adaa6` | `70d571a7a75867c09d38254b1252d5e2402adaa6` | PASS |
| `HEAD` symbolic ref | Still `refs/heads/main` (does not switch) | `refs/heads/main` | PASS |
| Index & working tree | `diff --cached` `""`, `status --porcelain` `""`, `notes.txt` & `todo.txt` untouched | `""`, `""`, `"alpha\nbeta\n"`, `"one\n"` | PASS |
| `refs/heads/topic` | Untouched at `B` (`4e75099...`) | `4e75099c62d47805aa782bcf3e9a3c7b63fd5d2d` | PASS |
| `refs/remotes/origin/develop` & bare `develop` | Still absent (`False`) | `False` | PASS |
| `branch.develop.remote` / `branch.develop.merge` | Unset (`None`) | `None` / `None` | PASS |

### 3. After `git push -u origin develop`

| Check | Expected | Actual | Status |
| --- | --- | --- | --- |
| Exit code | `0` | `0` | PASS |
| Bare `origin.git` `refs/heads/develop` | `C` (`b6fe180...`) | `b6fe180f580279e4240ac8a39eef3939e267e368` | PASS |
| Local `refs/remotes/origin/develop` | `C` (`b6fe180...`) | `b6fe180f580279e4240ac8a39eef3939e267e368` | PASS |
| `git config --local branch.develop.remote` | `"origin"` | `"origin"` | PASS |
| `git config --local branch.develop.merge` | `"refs/heads/develop"` | `"refs/heads/develop"` | PASS |
| `git rev-parse --abbrev-ref develop@{upstream}` | `"origin/develop"` | `"origin/develop"` | PASS |
| `HEAD` symbolic ref & OID | Still `refs/heads/main` at `C` | `refs/heads/main` at `b6fe180...` | PASS |
| Index & working tree | Clean & unchanged (`""`, `notes.txt`, `todo.txt`) | Clean & unchanged | PASS |
| Local & bare `main` / `topic` | `main` at `C`, `topic` at `B` unchanged | `main` at `b6fe180...`, `topic` at `4e75099...` | PASS |

### 4. Documentation Integrity

- **Guide file:** `docs/additional-material/git_workflow_scenarios/gitflow.md`
- **Anchors verified (`16/16`):** `# Gitflow`, `<br />`, `## Implementation`, `## Advantages`, `## Disadvantages`, `## Summary`, `git branch develop`, `git push -u origin develop`, `git flow init`, `Prediction-and-Verification Exercise`, `refs/heads/develop`, `refs/remotes/origin/develop`, `git symbolic-ref HEAD`, `git rev-parse --abbrev-ref develop@{upstream}`, `branch.develop.remote`, `branch.develop.merge`.

## Ref, Tracking, and Status Snapshots

| Checkpoint | `HEAD` | Local `refs/heads/*` | Local `refs/remotes/origin/*` | Bare `origin.git` | `branch.develop` tracking | `status --porcelain` |
| --- | --- | --- | --- | --- | --- | --- |
| Initial | `refs/heads/main` -> `b6fe180` | `main=b6fe180`, `topic=4e75099` | `main=b6fe180`, `topic=4e75099` | `main=b6fe180`, `topic=4e75099` | _(unset)_ | `""` |
| After `git branch develop` | `refs/heads/main` -> `b6fe180` | `develop=b6fe180`, `main=b6fe180`, `topic=4e75099` | `main=b6fe180`, `topic=4e75099` | `main=b6fe180`, `topic=4e75099` | _(unset)_ | `""` |
| After `git push -u origin develop` | `refs/heads/main` -> `b6fe180` | `develop=b6fe180`, `main=b6fe180`, `topic=4e75099` | `develop=b6fe180`, `main=b6fe180`, `topic=4e75099` | `develop=b6fe180`, `main=b6fe180`, `topic=4e75099` | `remote=origin`, `merge=refs/heads/develop` (`origin/develop`) | `""` |
