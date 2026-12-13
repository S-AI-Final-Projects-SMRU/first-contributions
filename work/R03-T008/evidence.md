# R03-T008 Verification Evidence

## Commands Executed

```bash
python3 -m unittest tests/guides/test_amending_a_commit.py
python3 work/R03-T008/check.py --json-out work/R03-T008/results.json
python3 work/R03-T008/check.py
```

- **Exit code:** `0`
- **Unittest result:** `Ran 3 tests in 0.660s` (`OK`)
- **Check script result:** `PASS`
- **Structured JSON evidence:** `work/R03-T008/results.json`

## Tool Versions

- `git --version`: `git version 2.54.0 (Apple Git-157)`
- `python3 --version`: `Python 3.15.2`

## Inputs

- **Isolation:** `tempfile.TemporaryDirectory()` with isolated Git config (`GIT_CONFIG_NOSYSTEM=1`, `GIT_CONFIG_SYSTEM=/dev/null`, temporary `HOME`, `XDG_CONFIG_HOME`, empty `GIT_CONFIG_GLOBAL`, `GIT_TERMINAL_PROMPT=0`, and local `user.name`, `user.email`, `commit.gpgsign=false`).
- **Remotes & branches:** Local bare remote (`remote.git`, `git init --bare -b main`) connected via `file://` URL as `origin`; local working repo initialized on `main` (`git init -b main`).
- **Author:** `Course Student <student@example.invalid>`
- **Commits captured dynamically via `git rev-parse` (hashes vary across runs due to commit timestamps; values below match `work/R03-T008/results.json`):**
  - **Commit A:** `50acea5dee1c2b89e38020dda87c3f1f3c70180e` — creates `notes.txt` with `"alpha\n"`
  - **Commit B:** `12858b5408c12f7e561f9c1025d5a2ec6c3c2038` — appends `"beta\n"` to `notes.txt`; branch `topic` created at `B`
  - **Commit C:** `3e9ca19c4a9aef4897784eefc9aaeed4d8064ff3` — adds `todo.txt` with `"one\n"` on `main` (both `main` and `topic` pushed to `origin` before amending)
  - **Amended Commit (`C_amended`):** `7d215e795412575d799285e2addaaaaefd91243b` — appends `"two\n"` to `todo.txt`, stages with `git add todo.txt`, and amends Commit `C` via `git commit --amend -m "Add todo.txt with two items"`

## Expected vs. Actual Outputs

### 1. Happy Path (`omit_amend=False`)

| Check | Expected | Actual | Status |
| --- | --- | --- | --- |
| `refs/heads/main` hash changed (`C_amended != C`) | `True` | `True` (`7d215e7... != 3e9ca19...`) | PASS |
| `main^` equals Commit `B` | `12858b5408c12f7e561f9c1025d5a2ec6c3c2038` | `12858b5408c12f7e561f9c1025d5a2ec6c3c2038` | PASS |
| `git rev-list --count main` | `3` | `3` | PASS |
| Latest commit subject on `main` | `"Add todo.txt with two items"` | `"Add todo.txt with two items"` | PASS |
| `todo.txt` contents | `"one\ntwo\n"` | `"one\ntwo\n"` | PASS |
| `git status --porcelain` | `""` (empty) | `""` (empty) | PASS |
| Local `refs/heads/topic` | `12858b5408c12f7e561f9c1025d5a2ec6c3c2038` | `12858b5408c12f7e561f9c1025d5a2ec6c3c2038` | PASS |
| Non-force `git push origin main` | Non-zero exit code (rejected non-fast-forward) | `rc=1` (`! [rejected] main -> main (non-fast-forward)`) | PASS |
| `git push --force-with-lease origin main` | `rc=0` | `rc=0` | PASS |
| Bare remote `refs/heads/main` after lease push | `7d215e795412575d799285e2addaaaaefd91243b` | `7d215e795412575d799285e2addaaaaefd91243b` | PASS |
| Local `refs/remotes/origin/main` after lease push | `7d215e795412575d799285e2addaaaaefd91243b` | `7d215e795412575d799285e2addaaaaefd91243b` | PASS |
| Bare remote `refs/heads/topic` after lease push | `12858b5408c12f7e561f9c1025d5a2ec6c3c2038` | `12858b5408c12f7e561f9c1025d5a2ec6c3c2038` | PASS |

### 2. Deliberate Omission Test (`omit_amend=True`)

| Check | Expected | Actual | Status |
| --- | --- | --- | --- |
| Skip `git commit --amend -m ...` | Raises `AssertionError` | Raised `AssertionError`: `Expected refs/heads/main to change from Commit C (ae048e3...) after \`git commit --amend\`, still at ae048e3...` | PASS |

### 3. Child-Failure Propagation & Temp-Dir Cleanup Check

| Check | Expected | Actual | Status |
| --- | --- | --- | --- |
| Failing `git rev-parse --verify refs/heads/nonexistent-branch` (`check=True`) | Raises `subprocess.CalledProcessError` with `returncode != 0` | Raised `CalledProcessError` (`rc=128`, `fatal: Needed a single revision`) | PASS |
| `TemporaryDirectory` path after exit (happy path) | Does not exist (`temp_dir_cleaned_up=True`) | `False` (`/var/folders/.../tmpaib9qe_7` removed) | PASS |
| `TemporaryDirectory` path after `CalledProcessError` unwind | Does not exist (`temp_dir_cleaned_up=True`) | `False` (`/var/folders/.../tmp0_rqwcx2` removed) | PASS |

### 4. Documentation & Unittest Validation

- **Guide file:** `docs/additional-material/git_workflow_scenarios/amending-a-commit.md`
- **Anchors verified (`10/10`):** `# Amending a Commit`, `## Changing a recent commit message after pushing to GitHub.`, `## Modifying a single commit`, `## Modifying commits on remote`, `git commit --amend -m`, `git push --force`, `--force-with-lease`, `## Verifying this guide`, `tests/guides/test_amending_a_commit.py`, `python3 -m unittest tests/guides/test_amending_a_commit.py`.
- **Relative doc link valid:** `True` (`../../../tests/guides/test_amending_a_commit.py` resolves to `tests/guides/test_amending_a_commit.py`).

### Final Ref Snapshots (Happy Path)

- **Local repository:**
  - `refs/heads/main`: `7d215e795412575d799285e2addaaaaefd91243b`
  - `refs/heads/topic`: `12858b5408c12f7e561f9c1025d5a2ec6c3c2038`
  - `refs/remotes/origin/main`: `7d215e795412575d799285e2addaaaaefd91243b`
  - `refs/remotes/origin/topic`: `12858b5408c12f7e561f9c1025d5a2ec6c3c2038`
- **Bare remote (`remote.git`):**
  - `refs/heads/main`: `7d215e795412575d799285e2addaaaaefd91243b`
  - `refs/heads/topic`: `12858b5408c12f7e561f9c1025d5a2ec6c3c2038`
