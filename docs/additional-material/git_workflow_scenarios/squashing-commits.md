# What is squashing?

In git, squashing refers to rewriting the history of your commits, so you end up with one commit with a description of the changes done.
It's usually done in open source projects because a lot of the history of a branch in open source projects is only relevant to the developer who created it, and this provides a simpler way to describe the changes made and also revert them if needed.

# How do you squash commits?

First, perform a git log to review the commits you would like to merge in your current branch.

```
git log
```

You should see a series of your commits like so:

```
commit blablabla
Author: omguhh
Date:   10/10/20
    Commit message 1

commit blablabla2
Author: omguhh
Date:   10/10/20
    Commit message 2
```

So now that you see the commits you wish to merge to one, we can move along into doing that with ```git rebase```. Assuming you're already familiar with ```git rebase```, we can starting squashing commits in the interactive mode of git rebase that you can activate like so:

```
git rebase -i
```

Now, with interactive rebasing you can specify the starting and end point of how far back you want to go with commits like so:

```
git rebase -i HEAD~2
```

Running this command will show you something like the following:

```
pick blablabla Changing test01.txt file
pick blablabla2 Adding dummy01.txt file

#
# Commands:
#  p, pick = use commit
#  r, reword = use commit, but edit the commit message
#  e, edit = use commit, but stop for amending
#  s, squash = use commit, but meld into previous commit
#  f, fixup = like "squash", but discard this commit's log message
#  x, exec = run command (the rest of the line) using shell
#
# These lines can be re-ordered; they are executed from top to bottom.
#
# If you remove a line here THAT COMMIT WILL BE LOST.
#
# However, if you remove everything, the rebase will be aborted.
#
# Note that empty commits are commented out
```

So if you want to squash ```blablabla2``` into ```blablablabla```, you would change the following :

```
pick blablabla Changing test01.txt file
squash blablabla2 Adding dummy01.txt file

```

If all goes well, you'd get a result that looks like this:

```
# This is a combination of 2 commits.
# The first commit's message is:
commit message 1

# This is the 2nd commit message:

commit message 2
```

That you can freely change before you decide to exit the editor to save these changes.

Running git log again should show you the commit message you entered before exiting the screen with the commits combined into one.

## Git State Transition When Squashing Commits

Suppose branch `main` has three commits (`A <- B <- C`), and branch `topic` points to commit `B`:

- Commit `A`: creates `notes.txt` with `"alpha\n"`
- Commit `B`: appends `"beta\n"` to `notes.txt` (branch `topic` is created here)
- Commit `C`: adds `todo.txt` with `"one\n"`

When you squash `B` and `C` into a single commit `BC` on `main` using `git rebase -i HEAD~2` (marking `B` as `pick` and `C` as `squash`), Git creates a new combined commit `BC` whose parent is `A`:

```text
BEFORE (git rebase -i HEAD~2):
  Refs & ancestry:  A <-- B <-- C
                          ^     ^
                        topic  main <-- HEAD   (main: 3 commits, HEAD attached to main)

  Staged (index):   notes.txt ("alpha\nbeta\n"), todo.txt ("one\n")   [matches tree of C]
  Working tree:     notes.txt ("alpha\nbeta\n"), todo.txt ("one\n")   [clean]

AFTER (B and C squashed into BC):
  Refs & ancestry:  A <-- BC
                     \    ^
                      \  main <-- HEAD         (main: 2 commits, new hash <BC>, HEAD attached to main)
                       \
                        `-- B
                            ^
                          topic                (topic: unchanged at original <B>)

  Staged (index):   notes.txt ("alpha\nbeta\n"), todo.txt ("one\n")   [matches tree of BC; same tree as C]
  Working tree:     notes.txt ("alpha\nbeta\n"), todo.txt ("one\n")   [clean; contents unchanged]
```

### How Squashing Affects Refs, Ancestry, the Index, and the Working Tree

- **Refs (`HEAD`, `main`, `topic`)**: `HEAD` stays attached to `refs/heads/main` (`git rev-parse --abbrev-ref HEAD` remains `main`). Because combining `B` and `C` produces a new commit object with a different parent (`A`) and message, `main` moves to the new commit `<BC>` (`git rev-parse main` changes). Branch `topic` is not checked out during the rebase, so `git rev-parse topic` still points to the original commit `<B>`.
- **Commit ancestry**: Before the squash, `main` has 3 reachable commits (`C -> B -> A`). Afterward, `git rev-list --count main` drops from `3` to `2` (`BC -> A`), and `git rev-parse main^` resolves directly to `<A>`. Commit `B` remains reachable via `topic`, so `git log --oneline --graph --decorate --all` shows `main` and `topic` diverging at `A`.
- **Staged files (index)**: Even though commit `<BC>` has a new commit ID, it combines the exact changes from `B` and `C`, so `git rev-parse main^{tree}` equals `<C>^{tree}`. Once the rebase completes, the index matches `<BC>` with no staged changes remaining (`git diff --cached` is empty).
- **Working-tree files**: Both `notes.txt` (`"alpha\nbeta\n"`) and `todo.txt` (`"one\n"`) retain their exact contents, and `git status --porcelain` is empty.

### Reproducible Example and Verification

Run these commands in a clean temporary repository to verify each changed object with `git log`, `git rev-parse`, and `git status`:

```bash
mkdir git-squash-demo && cd git-squash-demo
git init -b main
git config user.name "Course Student"
git config user.email "student@example.invalid"

# Commit A
printf "alpha\n" > notes.txt
git add notes.txt
git commit -m "Commit A: add notes.txt"
COMMIT_A=$(git rev-parse HEAD)

# Commit B + branch topic at B
printf "beta\n" >> notes.txt
git add notes.txt
git commit -m "Commit B: append beta"
COMMIT_B=$(git rev-parse HEAD)
git branch topic "$COMMIT_B"

# Commit C
printf "one\n" > todo.txt
git add todo.txt
git commit -m "Commit C: add todo.txt"
COMMIT_C=$(git rev-parse HEAD)
TREE_BEFORE=$(git rev-parse main^{tree})

# Inspect state before squashing
git log --oneline --graph --decorate --all
git rev-list --count main   # 3
git status --porcelain      # empty

# Squash B and C into one commit on main (change the 2nd "pick" to "squash")
git rebase -i HEAD~2

# Confirm state transitions after squashing
MAIN_AFTER=$(git rev-parse main)
test "$MAIN_AFTER" != "$COMMIT_C"
test "$(git rev-list --count main)" -eq 2
test "$(git rev-parse main^)" = "$COMMIT_A"
test "$(git rev-parse --abbrev-ref HEAD)" = "main"
test "$(git rev-parse topic)" = "$COMMIT_B"
test "$(git rev-parse main^{tree})" = "$TREE_BEFORE"
test -z "$(git status --porcelain)"
git log --oneline --graph --decorate --all
```
