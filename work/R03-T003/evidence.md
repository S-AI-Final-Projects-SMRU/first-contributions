# R03-T003 Verification Evidence

## Command Executed

```bash
python3 work/R03-T003/check.py
```

- **Exit code:** `0`
- **Result:** `PASS`

## Tool Versions

- `git --version`: `git version 2.54.0 (Apple Git-157)`
- `python3 --version`: `Python 3.15.2`

## Inputs

- **Temporary repository:** `tempfile.TemporaryDirectory()` initialized with `git init -b main` (run independently for both `ORIG_HEAD` and `<reflog-entry>` recovery paths; commit hashes below are from the recorded run and are captured dynamically on each run, while tree hashes are invariant)
- **Author:** `Course Student <student@example.invalid>`
- **Initial commits and branches:**
  - **Commit A:** created `notes.txt` with `"alpha\n"` (`da464f86523b83463602e42be0541a6d28339d36`)
  - **Commit B:** appended `"beta\n"` to `notes.txt`, created branch `topic` at `B` (`c2d4481da5b999cf1e5256ee9ca0a8851e0804f5`, tree `f85b72cccab2aab0cfca333f78ab1ff302be5f7b`)
  - **Commit C:** created `todo.txt` with `"one\n"` on `main` (`f21ee9f3778a6a2249f4d3ec6a30c4103930d05f`, tree `70d571a7a75867c09d38254b1252d5e2402adaa6`)
- **Reversible mistake:** `git switch topic` followed by `git rebase main` (moved `topic` to `f21ee9f3778a6a2249f4d3ec6a30c4103930d05f` and introduced `todo.txt` onto `topic`)
- **Recovery mechanisms tested:**
  1. `git reset --hard ORIG_HEAD` (resolved `ORIG_HEAD` -> `c2d4481da5b999cf1e5256ee9ca0a8851e0804f5`)
  2. `git reset --hard HEAD@{2}` (resolved dynamically from `git reflog` right before `rebase (start)` -> `c2d4481da5b999cf1e5256ee9ca0a8851e0804f5`)

## Expected vs. Actual Results

| Check | Expected | Actual (`ORIG_HEAD` run) | Actual (`git reflog` run) | Status |
| --- | --- | --- | --- | --- |
| Post-mistake state changed (`HEAD`, `HEAD^{tree}`, `todo.txt`) | Moved away from `B` to `C`, `todo.txt` present | `f21ee9f3778a6a2249f4d3ec6a30c4103930d05f`, tree `70d571a7a75867c09d38254b1252d5e2402adaa6`, `todo.txt` present | `f21ee9f3778a6a2249f4d3ec6a30c4103930d05f`, tree `70d571a7a75867c09d38254b1252d5e2402adaa6`, `todo.txt` present | PASS |
| Recovery point (`ORIG_HEAD`, `HEAD@{2}`, `topic@{1}`) | `c2d4481da5b999cf1e5256ee9ca0a8851e0804f5` | `c2d4481da5b999cf1e5256ee9ca0a8851e0804f5` | `c2d4481da5b999cf1e5256ee9ca0a8851e0804f5` | PASS |
| Recovered commit hash (`git rev-parse HEAD` & `topic`) | `c2d4481da5b999cf1e5256ee9ca0a8851e0804f5` | `c2d4481da5b999cf1e5256ee9ca0a8851e0804f5` | `c2d4481da5b999cf1e5256ee9ca0a8851e0804f5` | PASS |
| Recovered tree hash (`git rev-parse HEAD^{tree}`) | `f85b72cccab2aab0cfca333f78ab1ff302be5f7b` | `f85b72cccab2aab0cfca333f78ab1ff302be5f7b` | `f85b72cccab2aab0cfca333f78ab1ff302be5f7b` | PASS |
| `notes.txt` content on `topic` | `"alpha\nbeta\n"` | `"alpha\nbeta\n"` | `"alpha\nbeta\n"` | PASS |
| `todo.txt` absent on `topic` (filesystem + `git ls-files`) | Absent (`tracked=['notes.txt']`) | Absent (`tracked=['notes.txt']`) | Absent (`tracked=['notes.txt']`) | PASS |
| Branch & clean status (`HEAD`, `main`, `git status --porcelain`) | `HEAD -> topic`, `main` at `C`, `""` | `HEAD -> topic`, `main` at `f21ee9f3778a6a2249f4d3ec6a30c4103930d05f`, `""` | `HEAD -> topic`, `main` at `f21ee9f3778a6a2249f4d3ec6a30c4103930d05f`, `""` | PASS |

## Observed Reflog & Log Output

**`git reflog -n 6` after mistake (`git rebase main`):**

```text
f21ee9f HEAD@{0}: rebase (finish): returning to refs/heads/topic
f21ee9f HEAD@{1}: rebase (start): checkout main
c2d4481 HEAD@{2}: checkout: moving from main to topic
f21ee9f HEAD@{3}: commit: Commit C: create todo.txt
c2d4481 HEAD@{4}: commit: Commit B: append beta to notes.txt
da464f8 HEAD@{5}: commit (initial): Commit A: create notes.txt
```

**`git log --oneline --decorate --all` after mistake:**

```text
f21ee9f (HEAD -> topic, main) Commit C: create todo.txt
c2d4481 Commit B: append beta to notes.txt
da464f8 Commit A: create notes.txt
```

**`git log --oneline --decorate --all` after recovery (`git reset --hard ORIG_HEAD` / `git reset --hard HEAD@{2}`):**

```text
f21ee9f (main) Commit C: create todo.txt
c2d4481 (HEAD -> topic) Commit B: append beta to notes.txt
da464f8 Commit A: create notes.txt
```
