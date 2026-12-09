# Deleting a locally created Branch

This will be handy when you accidentally misspelled a branch name.

This can be done in *3* ways

```
git branch -D <branch_name>
```

```
git branch --delete --force <branch_name>  # Same as -D
```

```
git branch --delete  <branch_name>         # Error on unmerge
```

-D stands for --delete --force which will delete the branch even it's not merged (force delete), but you can also use -d which stands for --delete which throws an error respective of the branch merge status...

## Local vs. Remote Refs: Which Branch Is Affected

`git branch --delete` (`-d`), `git branch --delete --force`, and `git branch -D` only operate on **local branch refs** (`refs/heads/<branch_name>`). They never modify remote branches or remote-tracking refs.

When you delete a local branch named `topic` (after pushing `main` and `topic` to `origin`):

| Ref | Location | Role | Affected by `git branch -D topic` / `--delete`? |
| --- | --- | --- | --- |
| `refs/heads/topic` | Local repository | Local `topic` branch | **Yes — deleted** (if not currently checked out) |
| `refs/heads/main` | Local repository | Local `main` branch | **No — stays fixed** |
| `refs/remotes/origin/topic` | Local repository | Cached remote-tracking ref for `origin`'s `topic` | **No — stays fixed** |
| `refs/remotes/origin/main` | Local repository | Cached remote-tracking ref for `origin`'s `main` | **No — stays fixed** |
| `refs/heads/topic` | Remote repository (`origin`) | Branch on the remote server | **No — stays fixed** |
| `refs/heads/main` | Remote repository (`origin`) | Default branch on the remote server | **No — stays fixed** |

- To also delete the branch on the remote repository (`refs/heads/topic` on `origin`), see [Removing a branch from your repository](removing-branch-from-your-repository.md) (`git push origin --delete topic`).
- To clean up stale local remote-tracking refs such as `refs/remotes/origin/topic` after deleting the remote branch, run `git fetch --prune`.

## Current Branch (`topic`) vs. Deleting from `main`

What each command does depends on which branch `HEAD` points to and whether the target branch has unmerged commits:

1. **While `topic` is checked out (`HEAD -> refs/heads/topic`):**
   - `git branch --delete topic`, `git branch --delete --force topic`, and `git branch -D topic` **all fail** with an error (`cannot delete branch 'topic' used by worktree at ...`). Git refuses to delete the active branch, even with `--force` / `-D`.
   - Trying `git branch --delete main` while on `topic` (when `main` has commits not merged into `topic` and no upstream tracking ref at `main`'s tip) also fails with `error: the branch 'main' is not fully merged`.
2. **After switching to `main` (`git checkout main`, so `HEAD -> refs/heads/main`):**
   - **Merged branch:** If `topic` points to a commit already reachable from `main` (or from `topic`'s configured upstream ref), `git branch --delete topic` succeeds and deletes `refs/heads/topic`.
   - **Unmerged branch:** If `topic` has local commits not reachable from `main` (and not reachable from an upstream ref such as `refs/remotes/origin/topic`), `git branch --delete topic` fails with `error: the branch 'topic' is not fully merged`, leaving `refs/heads/topic` intact.
   - **Force delete:** Both `git branch --delete --force topic` and `git branch -D topic` perform the exact same operation and delete `refs/heads/topic` regardless of merge status, while leaving `refs/heads/main`, `refs/remotes/origin/*`, and remote `refs/heads/*` untouched.

## Example Using Local and Remote Refs Explicitly

The following self-contained example uses a local bare remote (`remote.git` via `file://`) and a local working repository so you can inspect every local and remote ref before and after deletion:

```bash
mkdir branch-delete-demo && cd branch-delete-demo
git init --bare -b main remote.git
REMOTE_URL="file://$(pwd)/remote.git"

git init -b main local-repo
cd local-repo
git config user.name "Course Student"
git config user.email "student@example.invalid"
git remote add origin "$REMOTE_URL"

# Commit A, Commit B (with branch topic at B), and Commit C on main
printf "alpha\n" > notes.txt
git add notes.txt
git commit -m "Commit A: add notes.txt"

printf "beta\n" >> notes.txt
git add notes.txt
git commit -m "Commit B: append beta"
COMMIT_B=$(git rev-parse HEAD)
git branch topic "$COMMIT_B"

printf "one\n" > todo.txt
git add todo.txt
git commit -m "Commit C: add todo.txt"

# Push main and topic to the bare remote so remote refs exist
git push origin main topic

# 1. Checked out on topic: deleting the current branch always fails
git checkout topic
git branch --delete topic           # fails: cannot delete branch 'topic'
git branch --delete --force topic   # fails: cannot delete branch 'topic'
git branch -D topic                 # fails: cannot delete branch 'topic'

# Add an unmerged local commit D on topic (not in main, not pushed to origin)
printf "wip\n" > draft.txt
git add draft.txt
git commit -m "Commit D: unmerged work on topic"
COMMIT_D=$(git rev-parse HEAD)

# 2. Switch to main: --delete errors on unmerged branch, while --delete --force / -D succeed
git checkout main
git branch --delete topic           # fails: the branch 'topic' is not fully merged
git branch --delete --force topic   # succeeds: deletes local refs/heads/topic

# Recreate topic at Commit D to verify -D behaves identically
git branch topic "$COMMIT_D"
git branch -D topic                 # succeeds: same behavior as --delete --force

# 3. Verify local refs vs. remote refs
git show-ref
# refs/heads/main            -> Commit C (unchanged)
# refs/remotes/origin/main   -> Commit C (unchanged)
# refs/remotes/origin/topic  -> Commit B (unchanged; local deletion did not touch it)
# (refs/heads/topic is gone locally)

git --git-dir=../remote.git show-ref
# refs/heads/main            -> Commit C (unchanged)
# refs/heads/topic           -> Commit B (unchanged on remote origin)
```
