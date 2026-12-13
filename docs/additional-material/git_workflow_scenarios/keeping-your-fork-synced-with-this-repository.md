# Keeping your fork synced with this repository

First, the flow for a full sync should be understood, which is important. In this schema, there are 3 different repos: my public repo on Github `github.com/firstcontributions/first-contributions.git`, your fork of the repo on GitHub `github.com/Your-Name/first-contributions/` and your local machine's repo from which you are suppose to work. This kind of cooperation is typical for open source projects and called `Triangle Workflows`.

<img style="float;" src="https://firstcontributions.github.io/assets/additional-material/triangle_workflow.png" alt="triangle workflow" />

To keep your two repos up-to-date with my public repo, we first have to fetch and merge the public repo with your local machine's repo.
Our second move will be to push your local repo to your GitHub fork. As you've seen earlier, it's only from your fork that you can ask for a "pull request". So your GitHub fork is the last repo to be updated.

## Precondition Checklist

Before running `git status`, `git checkout main`, `git remote add upstream https://github.com/firstcontributions/first-contributions.git`, `git fetch upstream`, `git rebase upstream/main`, and `git push origin main`, verify these prerequisites:

- **Repository & remote state:** You are inside a valid Git repository (`git rev-parse --is-inside-work-tree` returns `true`), `origin` points to your fork, and `upstream` is not already configured (check with `git remote -v`).
- **Current branch:** A local `main` branch exists; inspect your active branch with `git status` and switch with `git checkout main` if you are on a feature branch (e.g., `topic`).
- **Working tree & staged changes:** No uncommitted or staged changes exist (`git status --porcelain` and `git diff --cached --name-only` are empty) so switching branches and rebasing will not fail or cause unexpected conflicts.
- **Required local Git config:** Repository-local identity (`user.name` and `user.email`) is set with `git config --local` (leaving global Git configuration untouched).

### Minimal Setup Example

From an already-cloned working repository (for example, while currently checked out on `topic`):

```bash
# 1. Verify valid work tree and configure repo-local identity (leaves ~/.gitconfig untouched)
git rev-parse --is-inside-work-tree
git config --local user.name "Course Student"
git config --local user.email "student@example.invalid"

# 2. Verify clean staged/working state, branch, and remotes before adding upstream
git diff --cached --name-only    # expect empty output
git status --porcelain           # expect empty output
git status                       # verify current branch (e.g., On branch topic)
git remote -v                    # verify origin points to your fork and upstream is absent

# 3. Switch to main and add upstream before syncing
git checkout main
git remote add upstream https://github.com/firstcontributions/first-contributions.git
```

Now, let's see how to do it:

First, you must be on your main branch. To know which branch you are on, check the first line of:
```
git status
```
if you are not already on main:
```
git checkout main
```

Then you should add my public repo to your git with `add upstream remote-url`:
```
git remote add upstream https://github.com/firstcontributions/first-contributions.git
```
This is a way of telling git that another version of this project exists in the specified url and we're calling it `upstream`. Once your git has a name let's fetch the latest version of the public repository:
```
git fetch upstream
```

You've just fetched the latest version of my fork (`upstream` remote). Now, you need to merge the public repository into your main branch.
```
git rebase upstream/main
```
Here you're merging the public repository with your main branch. Your local machine's main branch is now up-to-date. Lastly, if you push your main branch to your fork, your GitHub fork will also have the changes:
```
git push origin main
```
Notice here you're pushing to the remote named `origin`.

If you want to fetch and merge the latest changes of my fork (`upstream` remote) to your local branch at same time then you can directly go for:
```
git pull upstream main
```

So by now or at this point, all your repositories are up-to-date. Well done! You should do this, every time your GitHub repo tells you that you are a few commits behind.

## Comparing `git fetch upstream` + `git rebase upstream/main` vs. `git pull --no-ff upstream main`

When your local `main` branch is behind `upstream/main` (for example, local `main` is at commit `B` while `upstream/main` has advanced to `C`), fetching and rebasing yields a different commit graph and ref state than `git pull --no-ff upstream main`, even though both produce the exact same file contents and tree snapshot.

| Aspect | `git fetch upstream` + `git rebase upstream/main` (Guide Workflow) | `git pull --no-ff upstream main` |
| --- | --- | --- |
| **Preconditions** | Start on `main` (`git status` / `git checkout main`), with a clean working tree/index and `upstream` configured (`git remote add upstream <url>`). `git fetch` updates `upstream/main` before changing `main`. | Same starting branch (`main`), clean working tree/index, and `upstream` remote configured; fetches `upstream` `main` and immediately forces a merge commit (prompts for a merge message unless `--no-edit` is given). |
| **Resulting Commit/Ref State** | When `main` is strictly behind at `B`, `main` fast-forwards linearly to `C` (`refs/heads/main == refs/remotes/upstream/main == C`, 1 parent `B`). `git rev-list --left-right --count upstream/main...main` returns `0\t0` (`0` commits ahead). Unrelated branch `topic` remains at `B`. | Creates a new 2-parent merge commit `M != C` on `main` (`M^1 == B`, `M^2 == C`), while `refs/remotes/upstream/main` points to `C`. `git rev-list --left-right --count upstream/main...main` returns `0\t1` (`1` commit ahead). Unrelated branch `topic` remains at `B`. |
| **Index/Worktree State** | Updates index and working tree to `C^{tree}`; `git status --porcelain` is empty (clean). | Updates index and working tree to the identical `C^{tree}`; `git status --porcelain` is empty (clean). |
| **History Shape** | Linear history (`A -> B -> C`) with no merge commit, matching `upstream/main` commit-for-commit. | Non-linear diamond/merge history (`M` joining `B` and `C`), placing local `main` 1 commit ahead of `upstream/main`. |

### Reproducible Example

You can reproduce and inspect both workflows side-by-side in an isolated temporary directory starting from commit `B` (`A -> B` locally on `main` and `topic`, `HEAD` initially on `topic`, and `A -> B -> C` on `upstream/main`):

```bash
TMP_DIR=$(mktemp -d)

# 1. Build upstream.git (A -> B -> C) and two local repos at B (main & topic at B, HEAD on topic)
git init --bare -b main "$TMP_DIR/upstream.git"
git init -b main "$TMP_DIR/seed"
git -C "$TMP_DIR/seed" config user.name "Course Student"
git -C "$TMP_DIR/seed" config user.email "student@example.invalid"

printf "alpha\n" > "$TMP_DIR/seed/notes.txt"
git -C "$TMP_DIR/seed" add notes.txt
git -C "$TMP_DIR/seed" commit -m "Commit A: add notes.txt"

printf "beta\n" >> "$TMP_DIR/seed/notes.txt"
git -C "$TMP_DIR/seed" add notes.txt
git -C "$TMP_DIR/seed" commit -m "Commit B: append beta to notes.txt"

for name in repo_rebase repo_pull_merge; do
  git clone "file://$TMP_DIR/seed" "$TMP_DIR/$name"
  git -C "$TMP_DIR/$name" remote remove origin
  git -C "$TMP_DIR/$name" config user.name "Course Student"
  git -C "$TMP_DIR/$name" config user.email "student@example.invalid"
  git -C "$TMP_DIR/$name" checkout -b topic
done

printf "one\n" > "$TMP_DIR/seed/todo.txt"
git -C "$TMP_DIR/seed" add todo.txt
git -C "$TMP_DIR/seed" commit -m "Commit C: add todo.txt"
git -C "$TMP_DIR/seed" push "file://$TMP_DIR/upstream.git" main

# 2. In both repos, run the guide's setup anchors from topic -> main
for name in repo_rebase repo_pull_merge; do
  (
    cd "$TMP_DIR/$name"
    git status
    git checkout main
    git remote add upstream "file://$TMP_DIR/upstream.git"
  )
done

# 3a. Guide workflow: fetch + rebase (linear fast-forward to C)
(
  cd "$TMP_DIR/repo_rebase"
  git fetch upstream
  git rebase upstream/main
  git rev-parse refs/heads/main refs/remotes/upstream/main refs/heads/topic "main^{tree}"
  git rev-list --parents -n 1 main
  git rev-list --left-right --count upstream/main...main
  git status --porcelain
)

# 3b. Merge-pull workflow: pull --no-ff (new 2-parent merge commit M != C)
(
  cd "$TMP_DIR/repo_pull_merge"
  git pull --no-ff --no-edit upstream main
  git rev-parse refs/heads/main refs/remotes/upstream/main refs/heads/topic "main^{tree}"
  git rev-list --parents -n 1 main
  git rev-list --left-right --count upstream/main...main
  git status --porcelain
)
```

**Observable differences:**
- **`git fetch upstream` + `git rebase upstream/main` (`repo_rebase`):** `refs/heads/main` fast-forwards linearly to `C` (`refs/heads/main == refs/remotes/upstream/main == C`), `git rev-list --parents -n 1 main` shows 1 parent (`B`), and `git rev-list --left-right --count upstream/main...main` prints `0\t0` (`0` commits ahead).
- **`git pull --no-ff upstream main` (`repo_pull_merge`):** `refs/heads/main` advances to a new 2-parent merge commit `M != C` (parents `B` and `C`), `refs/remotes/upstream/main` points to `C`, and `git rev-list --left-right --count upstream/main...main` prints `0\t1` (`1` commit ahead).
- **Identical tree, worktree, index, and `topic`:** Both workflows reach the identical tree `C^{tree}` (`notes.txt` with `alpha\nbeta\n` and `todo.txt` with `one\n`), leave a clean worktree and index (empty `git status --porcelain`), and keep `refs/heads/topic` unchanged at commit `B`.

