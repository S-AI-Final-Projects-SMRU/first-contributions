# Moving a commit to a different branch
What if you commit a change, and then realize that you committed to a different branch?
How can you change that? This is what this tutorial covers.

## Moving the latest commits to an existing branch
To do this, type:

```git reset HEAD~ --soft``` - Undoes the last commit, but leaves the changes available.  
```git stash``` - Records the state of the directory.  

```git checkout name-of-the-correct-branch``` - Switches to another branch.
```git stash pop``` - Removes latest stashed state.  
```git add .``` - Or try adding individual files.  
```git commit -m "your message here"``` - Saves and Commits the changes.  

Now your changes are on the correct branch


### Moving the latest commits to a new Branch
To do this, type:  
```git branch newbranch``` -  Creates a new Branch. Saving all the Commits.  
```git reset --hard HEAD~#``` - Move the current branch back by # commits. Remember, these commits will be gone from it  
```git checkout newbranch``` - Goes to the branch you created. It will have all the commits.  

Remember: Any changes not committed will be LOST.

## Troubleshooting: `git checkout` Fails When the Target Branch Does Not Exist

- **Triggering state:** The first workflow assumes the target branch already exists locally. If `main` starts at commit `C` (after `A -> B -> C`, where `C` adds `todo.txt`) and only `main` and `topic` exist locally, running `git reset HEAD~ --soft` and `git stash` moves `main` back to `B` and saves `todo.txt` in `refs/stash`. Running `git checkout feature` next fails because `feature` does not exist locally.
- **Error category & repository state:** Nonexistent target branch / unmatched ref or pathspec. Git exits with a non-zero status (the exact message varies across Git versions) and aborts the checkout, leaving `HEAD` on `main` at `B`, no `feature` branch created, and your stashed changes preserved in `refs/stash`.
- **Corrected command (smallest fix):**
  - To create and switch to the new branch `feature` in one step, add `-b`:
    ```bash
    git checkout -b feature
    git stash pop
    git add .
    git commit -m "your message here"
    ```
  - Or, to move the stashed changes onto an already-existing branch such as `topic`, pass that existing branch name instead (`git checkout topic`), then run `git stash pop`, `git add .`, and `git commit -m "your message here"`.

