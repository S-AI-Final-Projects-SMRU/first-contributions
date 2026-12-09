# R03-T005 Verification Evidence

## Command Executed

```bash
python3 work/R03-T005/check.py
```

- **Exit code:** `0`
- **Result:** `PASS`

## Tool Versions

- `git --version`: `git version 2.54.0 (Apple Git-157)`
- `python3 --version`: `Python 3.15.2`

## Inputs

- **Temporary workspace:** `tempfile.TemporaryDirectory()` with isolated `HOME` / `GIT_CONFIG_GLOBAL` (`<tmp>/home/.gitconfig`), `GIT_CONFIG_NOSYSTEM=1`, local repo initialized with `git init -b main`, and a second bare remote initialized with `git init --bare -b main` accessed via `file://` URL.
- **Author:** `Course Student <student@example.invalid>` (set with quoted `git config --global user.email` and `git config --global user.name`)
- **Base commits and branches:**
  - **Commit A:** created `notes.txt` with `"alpha\n"` (`5216a3fc0e26a22938c702d20899233b3de16210`)
  - **Commit B:** appended `"beta\n"` to `notes.txt`, created branch `topic` at `B` (`72fad1e5beff5423dd11e491c2d34bda7927ce18`)
  - **Commit C:** created `todo.txt` with `"one\n"` (`fcc773be5456ae5ccf7643afbd74af79c7a29a1d`)
- **Quoting, pathspec, and `--` disambiguation test cases:**
  - Unset identity `git -c user.useConfigOnly=true commit -m ...`
  - Unquoted `git config --global user.name Your Name` / `Course Student` / `Ada Lovelace Byron` and unquoted `git -c user.name=Course Student status` vs. quoted `git config --global user.name "Course Student"`
  - Unquoted vs. quoted + `--` operations on `"release notes.txt"` (Commit D: `f47a78734f081cd63f0671def7c33d9c5317bc41`) and `"sample data/item.txt"` inside `"sample data/"` (Commit E: `72c5ce173cd7ec42a615cd7f047fbbc123211513`)
  - Option-like filename `"-m"` (Commit F: `3c278884752965952bb57de399e0d13805503850`), file `topic` colliding with branch `topic` (Commit G: `40c4ee024858e9857f5a2c55a2992768ff5dbdd3`), and deleted `"release notes.txt"` history lookup (Commit H: `2ca1c2e1e765c5ddfcb50441e61076f993228e5b`)
  - Push of `main` and `topic` to `file://` bare remote and fresh clone verification

## Expected vs. Actual Results

| Check | Expected | Actual | Status |
| --- | --- | --- | --- |
| Unset identity `git commit` (`user.useConfigOnly=true`) | Exit `128`, stderr shows `*** Please tell me who you are.` and `git config --global` anchors | Exit `128`, prompt anchors matched | PASS |
| Unquoted `git config --global user.name` (2 args, unset) | Exit `0`, second word treated as `<value-pattern>` regex, saves only `"Your"` | Stored `"Your"` | PASS |
| Unquoted `git config --global user.name Course Student` (after `"Your Name"`) | Appends second `user.name` (`["Your Name", "Course"]`); subsequent quoted set fails with exit `5` | `['Your Name', 'Course']`; exit `5` (`warning: user.name has multiple values`) | PASS |
| Unquoted 3-word `user.name` and unquoted `-c user.name=Course Student` | `git config` exits `129` (`error: no action specified`); `git -c` exits `1` (`'Student' is not a git command`) | Exit `129` and exit `1` | PASS |
| Quoted `git config --global` identity | Saves `"Course Student"` and `"student@example.invalid"` | `Course Student <student@example.invalid>` | PASS |
| Unquoted `git add` / `git commit` on `"release notes.txt"` & `"sample data"` | `git add` exits `128` (`fatal: pathspec 'release'/'sample' did not match any files`); `git commit` exits `1` | Exit `128` and exit `1` | PASS |
| Quoted `git add -- "release notes.txt" "sample data/"` | Stages both quoted paths (`A  "release notes.txt"`, `A  "sample data/item.txt"`) | Exact porcelain status matched | PASS |
| Selective `git commit -- "release notes.txt"` (Commit D) | Commits only `["release notes.txt"]`; `"sample data/item.txt"` remains staged | `f47a787`: `['release notes.txt']`; `A  "sample data/item.txt"` staged | PASS |
| Quoted `git commit -- "sample data/"` (Commit E) | Commits `["sample data/item.txt"]`; working tree clean; `git ls-files` has all 4 files | `72c5ce1`: `['sample data/item.txt']`; clean working tree | PASS |
| Option-like path `-m` without vs. with `--` | `git commit -m ... -m` exits `129` (``error: switch `m' requires a value``); with `--` creates Commit F | Exit `129`; with `--` created `3c27888` | PASS |
| Filename vs. revision ambiguity (`topic` branch vs. `topic` file) | `git log --oneline topic` exits `128` (`both revision and filename`); `topic --` gives `[B, A]`; `-- topic` gives `[G]` | Exit `128`; `topic --`=`[72fad1e, 5216a3f]`; `-- topic`=`[40c4ee0]` | PASS |
| Deleted path ambiguity (`"release notes.txt"` after Commit H) | `git log --oneline "release notes.txt"` exits `128` (`unknown revision or path not in the working tree`); `-- "release notes.txt"` gives `[H, D]` | Exit `128`; `-- "release notes.txt"`=`[2ca1c2e, f47a787]` | PASS |
| `file://` bare remote push and clone verification | `origin/main` at `H`, `origin/topic` at `B`, spaced files and author intact in clone | `origin/main=2ca1c2e`, `origin/topic=72fad1e`, `release notes.txt`=`"v1\n"`, `sample data/item.txt`=`"row1\n"`, author=`Course Student <student@example.invalid>` | PASS |

## Observed Summary Output

```text
=== R03-T005 Paths and Quoting Verification Summary ===
Tool versions : git version 2.54.0 (Apple Git-157) | Python 3.15.2
Bare remote   : file:///var/folders/fb/2c_whdv14b1bc0ftff8g24qm0000gn/T/tmpxfiuutx5/remote.git
Captured dynamic commit IDs:
  - Commit A (notes.txt alpha)          : 5216a3fc0e26a22938c702d20899233b3de16210
  - Commit B (notes.txt beta, topic)    : 72fad1e5beff5423dd11e491c2d34bda7927ce18
  - Commit C (todo.txt one)             : fcc773be5456ae5ccf7643afbd74af79c7a29a1d
  - Commit D (release notes.txt)        : f47a78734f081cd63f0671def7c33d9c5317bc41
  - Commit E (sample data/item.txt)     : 72c5ce173cd7ec42a615cd7f047fbbc123211513
  - Commit F (-m)                       : 3c278884752965952bb57de399e0d13805503850
  - Commit G (file named topic)         : 40c4ee024858e9857f5a2c55a2992768ff5dbdd3
  - Commit H (remove release notes.txt) : 2ca1c2e1e765c5ddfcb50441e61076f993228e5b
Expected vs. Actual:
  [PASS] Unset identity `git commit` prompt
         expected: rc=128 with identity config hints
         actual  : rc=128 (prompt anchors matched)
  [PASS] Unquoted vs. quoted `git config --global user.name`
         expected: unquoted truncates/multi-values (rc=5) or errors (rc=129); quoted saves 'Course Student'
         actual  : unquoted=['Your Name', 'Course'], rc=5/129; quoted='Course Student'
  [PASS] Quoted spaces + `--` selective commits (`release notes.txt`, `sample data/`)
         expected: unquoted fails (rc=128/1); Commit D=['release notes.txt'], Commit E=['sample data/item.txt']
         actual  : unquoted rc=128/1; D=['release notes.txt'], E=['sample data/item.txt']
  [PASS] `--` disambiguation (`-m`, `topic` ref/file, deleted `release notes.txt`)
         expected: without `--` fails (rc=129/128); with `--` resolves exact commits
         actual  : -m rc=129->3c27888; topic rc=128->rev:72fad1e/path:40c4ee0; deleted rc=128->[2ca1c2e,f47a787]
  [PASS] `file://` bare remote push & clone verification
         expected: origin/main=2ca1c2e, origin/topic=72fad1e, spaced paths & author intact
         actual  : origin/main=2ca1c2e, origin/topic=72fad1e, author='Course Student <student@example.invalid>'
RESULT: PASS (all assertions succeeded)
```
