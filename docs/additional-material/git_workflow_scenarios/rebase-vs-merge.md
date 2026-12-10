# Rebase vs Merge

When contributing to open-source projects, it’s important to understand how to integrate your changes cleanly.  
Two common ways to bring updates from one branch into another are **merge** and **rebase**.


## What Is Rebase?

**Rebasing** replays your commits from one branch on top of another — effectively moving your work to start from the tip of another branch.  
This creates a **linear and clean commit history** without merge commits.

### Example

```bash
# Switch to your feature branch
git switch feature_branch

# Rebase your feature branch on top of main
git rebase main
```

Alternatively, 
```bash
git checkout <your-branch> 
git rebase <branch-you-want-to-copy-changes-from>
```
> `git switch <branch>` and `git checkout <branch>` both switch branches, but `switch` is newer and more user-friendly.

---
Both merge and rebase are used to integrate changes from one branch into another. 

**Merging** combines the histories of two branches by creating a new **merge commit**. It **preserves the true sequence of events**, showing exactly how and when branches diverged and rejoined. 

```bash
*   b576e33 (HEAD -> main) Merge branch 'feature' into main
|\
| * 22c5476 C4
| * b1a9c33 C3
* | f2a4d33 C2 (branch - 'feature')
|/
* c9f0a10 C1 (main)
```

**Rebasing**, on the other hand, **reapplies your commits** on top of another branch’s latest state. This effectively **keeps the commit history linear and clean**, as if all your work happened sequentially after the commits on the target branch. 

```bash
* e4d2b3c (HEAD -> feature) C4
* 3f68a71 C3 (branch - 'feature')
* f2a4d33 C2
* c9f0a10 C1 (main)
```

``` bash
# This command will display an ASCII-style commit graph directly in your terminal.
# It shows commit history in a tree-like structure.
git log --graph --oneline --all
```

## Merge vs Rebase

| **Feature**     | **Merge**                                      | **Rebase**                                  |
|------------------|------------------------------------------------|---------------------------------------------|
| **History**      | Preserves the true chronological history       | Creates a linear history                    |
| **Extra Commits**| Adds an extra merge commit                     | No extra commits                            |
| **Readability**  | Can become cluttered with merge commits        | Easier to read and follow                   |
| **Use Case**     | Ideal for public branches (e.g., `main`)       | Ideal for personal or feature branches      |


## Important Rule
**Never rebase a public/shared branch (like main).**
Rebasing rewrites commit history, which can cause problems for collaborators who have already based work on those commits.
Always rebase your personal or feature branch **onto main**, not the other way around.

> If the branch is shared — use merge.
> If the branch is personal — use rebase.


## Git Configuration Options
You can tell Git whether to merge or rebase when pulling updates:

```bash
# Always merge (default behavior)
git config pull.rebase false

# Always rebase by default (recommended for linear history)
git config --global pull.rebase true
```

**NOTE: Setting the global option ensures your local branches stay clean and linear without unnecessary merge commits.**


## Recovery

If you switch to a branch with `git switch feature_branch` (or `git checkout <your-branch>`) and run `git rebase main` by mistake, you can still undo the rebase and return to your exact pre-rebase commit.

> If the rebase is still paused on a merge conflict, run `git rebase --abort` to cancel it immediately. Once `git rebase main` finishes, `git rebase --abort` no longer applies—use `ORIG_HEAD` or `git reflog` instead.
>
> **Safety tip:** Practice destructive recovery commands like `git reset --hard` inside a disposable temporary repository before running them on important work.

### 1. Identify the Recovery Point

Immediately after `git rebase main` finishes, Git saves the pre-rebase `HEAD` commit in `ORIG_HEAD` and records every ref movement in the local reflog:

```bash
# Check the pre-rebase commit saved in ORIG_HEAD
git rev-parse ORIG_HEAD
git log -n 1 --oneline ORIG_HEAD

# Or inspect the reflog and find the entry right before "rebase (start)"
git reflog -n 10

# Or inspect the branch-specific reflog (for example, feature_branch@{1})
git reflog show feature_branch -n 5
```

> `ORIG_HEAD` points to the commit `HEAD` referenced before the rebase, unless a later `git reset`, `git merge`, `git rebase`, or `git pull` overwrites it. If `ORIG_HEAD` has changed, use the `<reflog-entry>` from `git reflog` (for example `HEAD@{2}` or `feature_branch@{1}`).

### 2. Recover the Pre-Rebase State

Ensure you are on the branch you want to restore (`git switch feature_branch` or `git checkout feature_branch`), then reset it back to the pre-rebase commit:

```bash
# Switch back to the rebased branch if you are not already on it
git switch feature_branch

# Option A: Recover directly using ORIG_HEAD
git reset --hard ORIG_HEAD

# Option B: Recover using a specific reflog entry from git reflog
git reset --hard <reflog-entry>
```

### 3. Verify the Recovered State

Verify that the branch history, tree snapshot, and working tree all match the pre-rebase state:

```bash
# Confirm the branch tip and commit history are restored
git log --oneline

# Confirm the restored tree hash matches the pre-rebase HEAD^{tree}
git rev-parse HEAD^{tree}

# Confirm the index and working tree are clean
git status
```

### 4. Reproducible Temporary Repository Example

You can safely test this full workflow inside an isolated temporary directory without touching any real repository:

```bash
TMP_REPO=$(mktemp -d)
cd "$TMP_REPO"

git init -b main
git config user.name "Course Student"
git config user.email "student@example.invalid"

# Commit A
printf "alpha\n" > notes.txt
git add notes.txt
git commit -m "Commit A: create notes.txt"

# Commit B + branch topic at B
printf "beta\n" >> notes.txt
git add notes.txt
git commit -m "Commit B: append beta to notes.txt"
git branch topic

# Commit C on main
printf "one\n" > todo.txt
git add todo.txt
git commit -m "Commit C: create todo.txt"

# Switch to topic and save pre-rebase commit and tree IDs
git switch topic
PRE_REBASE_COMMIT=$(git rev-parse HEAD)
PRE_REBASE_TREE=$(git rev-parse HEAD^{tree})

# Reversible mistake: rebase topic onto main (todo.txt appears on topic)
git rebase main
git log --oneline --decorate

# Identify recovery point and reset topic back to its pre-rebase state
git reflog -n 5
git reset --hard ORIG_HEAD

# Verify recovered commit, tree hash, working tree status, and files
test "$(git rev-parse HEAD)" = "$PRE_REBASE_COMMIT"
test "$(git rev-parse "HEAD^{tree}")" = "$PRE_REBASE_TREE"
test ! -e todo.txt
git log --oneline
git rev-parse "HEAD^{tree}"
git status
cat notes.txt
```

### What Cannot Be Recovered by This Method

`git reset --hard ORIG_HEAD` and `git reset --hard <reflog-entry>` only restore commits and tracked file snapshots that Git already recorded in the local object database. This method **cannot** recover:

- **Uncommitted or untracked working-tree changes:** Any unsaved or unstaged edits to tracked files are overwritten when `git reset --hard` resets the index and working tree to the target commit. Untracked files are never part of any commit or reflog entry, so if they were deleted or overwritten separately, `git reflog` cannot bring them back.
- **Unreachable commits already purged by garbage collection (`git gc`):** Once reflog entries expire (by default after 30 days for unreachable commits / 90 days for reachable entries, or sooner if `git reflog expire` and `git gc --prune=now` are run), Git permanently deletes unreferenced commit objects from the object database. After garbage collection removes those objects, neither `ORIG_HEAD` nor `git reflog` can recover them.

