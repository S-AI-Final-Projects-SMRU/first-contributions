# R03-T002 Verification Evidence

## Command Executed

```bash
python3 work/R03-T002/check.py
```

- **Exit code:** `0`
- **Result:** `PASS`

## Tool Versions

- `git --version`: `git version 2.54.0 (Apple Git-157)`
- `python3 --version`: `Python 3.15.2`

## Inputs

- **Temporary repository:** `tempfile.TemporaryDirectory()` initialized with `git init -b main`
- **Author:** `Course Student <student@example.invalid>`
- **Initial commits and branches:**
  - **Commit A:** created `notes.txt` with `"alpha\n"` (`4b95d5a69c795ab4d99b0d67e63674b5fa175c14`)
  - **Commit B:** appended `"beta\n"` to `notes.txt`, created branch `topic` at `B` (`55c67f7c7b263e902f55bf6f30a5f7f1d65cb636`)
  - **Commit C:** created `todo.txt` with `"one\n"` (`6a8108308ab6726ff33fa734a0e218f473a717f3`)
- **Operation:** Non-interactive `git rebase -i HEAD~2` marking Commit `B` as `pick` and Commit `C` as `squash` (new squashed commit on `main`: `3f50ece77ae87efa76c0f5422459c8dde96fd87f`)

## Expected vs. Actual Results

| Check | Expected | Actual | Status |
| --- | --- | --- | --- |
| `main` moved to a new commit hash (`git rev-parse main`) | New hash (`!= 6a8108308ab6726ff33fa734a0e218f473a717f3`, `!= A`, `!= B`) | `3f50ece77ae87efa76c0f5422459c8dde96fd87f` | PASS |
| `main` commit count (`git rev-list --count main`) | Dropped from `3` to `2` | `3 -> 2` | PASS |
| Squashed commit parent (`git rev-parse main^`) | `4b95d5a69c795ab4d99b0d67e63674b5fa175c14` (Commit A) | `4b95d5a69c795ab4d99b0d67e63674b5fa175c14` | PASS |
| `HEAD` attachment (`git rev-parse --abbrev-ref HEAD`, `git symbolic-ref HEAD`) | Attached to `main` (`refs/heads/main`) | `main` (`refs/heads/main`) | PASS |
| `topic` branch ref (`git rev-parse topic`) | `55c67f7c7b263e902f55bf6f30a5f7f1d65cb636` (unchanged Commit B) | `55c67f7c7b263e902f55bf6f30a5f7f1d65cb636` | PASS |
| Tree object ID (`git rev-parse main^{tree}`) | Unchanged `70d571a7a75867c09d38254b1252d5e2402adaa6` | `70d571a7a75867c09d38254b1252d5e2402adaa6` | PASS |
| Index & working tree status (`git status --porcelain`, `git diff --cached --name-status`) | Clean (empty string `""`) | `""` | PASS |
| `notes.txt` content | `"alpha\nbeta\n"` | `"alpha\nbeta\n"` | PASS |
| `todo.txt` content | `"one\n"` | `"one\n"` | PASS |

## Observed `git log --oneline --graph --decorate --all`

**Before squashing:**

```text
* 6a81083 (HEAD -> main) Commit C: add todo.txt
* 55c67f7 (topic) Commit B: append beta to notes.txt
* 4b95d5a Commit A: add notes.txt
```

**After squashing:**

```text
* 3f50ece (HEAD -> main) Commit BC: squash B and C
| * 55c67f7 (topic) Commit B: append beta to notes.txt
|/  
* 4b95d5a Commit A: add notes.txt
```
