# Configuring git

The first time you tried to commit using git, you might have gotten a prompt like the one below:

```bash
$ git commit
*** Please tell me who you are.

Run

git config --global user.email "you@example.com"
git config --global user.name "Your Name"

to set your account's default identity.
Omit --global to set the identity only in this repository.
```

Git needs to know who you are when you create a commit. When you are working collaboratively, you should be able to see who modified what parts of the project and when, and thus, git has been designed to create commits tied to a name and an email.

There are multiple ways to provide the `git commit` command with your email and name, and we'll go through some of them below.

### Global Config

When you store something in the global config, it is accessible system wide in all the repositories you work on. This is the preferred way and works for most use cases.

To store something in the global config, you use the `config` command as follows:

`$ git config --global <variable name> <value>`

In the case of user details, we run it as follows:

```
$ git config --global user.email "you@example.com"
$ git config --global user.name "Your Name"
```

### Repository Config

As the name says, these configurations are scoped to your current repository. If you want to commit to a particular repository, say, a work related project, with your company's email, then you could use this method.

To store something in the repository config, you use the `config` command  by omitting the `--global` flag as follows:

`$ git config <variable name> <value>`

In the case of user details, we run it as follows:

```
$ git config user.email "you@alternate.com"
$ git config user.name "Your Name"
```

### Command-line Config

These type of configurations are scoped to the current command only. All git commands take `-c` arguments before the action verb to set temporary configuration data.

To store something in the command line config, run your command as follows:

`$ git -c <variable-1>=<value> -c <variable-2>=<value> <command>`

In our example, we would run the commit command as follows:

`git -c user.name='Your Name' -c user.email='you@example.com' commit -m "Your commit message"`

### Note on Precedence

Among the three methods described here, the precedence order is `command-line > repository > global`. This means that, if a variable is configured in the command-line as well as globally, the command-line value would be used for the operation.

## Beyond User Details

We have dealt with only the user details till now while working with the config. However, there are several other configuration options available. Some of them are:

1.  `core.editor` - to specify the name of the editor used for writing commit messages, etc.
2.  `commit.template` - to specify a file on the system as the initial commit template.
3.  `color.ui` - to specify a boolean value for using colors in git's output.

We have abstracted some details for ease of understanding. For further reading, head over to [git-scm.com](https://git-scm.com/book/en/v2/Customizing-Git-Git-Configuration).

## Quoting Values and Paths With Spaces

When configuring Git identity or committing files whose names contain spaces, quotes prevent your shell from splitting a single value or path into multiple arguments, and `--` tells Git where options or revisions stop and file pathspecs begin.

### Why Quoting Is Required in `git config` and `git commit`

Your shell splits command arguments on whitespace before Git executes. Any value or path containing spaces must be quoted so Git receives it as a single argument:

1. **Identity values in `git config`:**

   ```bash
   $ git config --global user.email "you@example.com"
   $ git config --global user.name "Your Name"
   ```

   If `user.name` is left unquoted, Git reads `git config <name> <value> [<value-pattern>]` with the second word treated as a value-matching regex instead of part of your name:

   - Running `git config --global user.name Your Name` when `user.name` is unset exits `0` and silently saves only `Your`.
   - If `user.name` is already `"Your Name"` and you then run `git config --global user.name Course Student` unquoted, `Student` does not match `"Your Name"`, so Git appends a second `user.name` entry (`Course`). A later `git config --global user.name "Course Student"` fails with exit code `5`:

     ```text
     warning: user.name has multiple values
     error: cannot overwrite multiple values with a single value
            Use a regexp, --add or --replace-all to change user.name.
     ```

   - Passing three or more unquoted words (`git config --global user.name Ada Lovelace Byron`) fails with exit code `129` (`error: no action specified`).
   - Using inline `-c` unquoted (`git -c user.name=Your Name commit`) causes Git to interpret `Name` as the subcommand (`git: 'Name' is not a git command. See 'git --help'.`).
   - Although `you@example.com` contains no spaces, quoting `"you@example.com"` protects against shell special characters.

2. **Paths with spaces in `git add` and `git commit` (`"release notes.txt"` and `"sample data/"`):**

   Without quotes, the shell splits `"release notes.txt"` into `release` and `notes.txt`, and `"sample data/"` into `sample` and `data/`:

   ```bash
   $ git add release notes.txt
   fatal: pathspec 'release' did not match any files

   $ git add sample data
   fatal: pathspec 'sample' did not match any files

   $ git commit -m "Update release notes" release notes.txt
   error: pathspec 'release' did not match any file(s) known to git
   ```

   Even worse, if a file named `release` happened to exist alongside `notes.txt`, an unquoted command would act on those two files instead of `"release notes.txt"`.

### Resolving Ambiguity With `--`

`--` serves two related disambiguation roles in Git commands:

1. **Separating options from pathspecs in `git commit` (`git commit [options] [--] [<pathspec>...]`):**
   `git commit` does not accept revision arguments, so `--` explicitly ends option parsing and marks every subsequent argument as a pathspec (for example, `git commit -m "Add release notes" -- "release notes.txt"`). This ensures paths are never mistaken for flags—for instance, a file literally named `-m` fails without `--` (`git commit -m "Add -m" -m` exits `129` with ``error: switch `m' requires a value``) and succeeds with `--` (`git commit -m "Add -m" -- -m`).

2. **Resolving filename vs. revision ambiguity in commands such as `git log` and `git diff`:**
   Commands that accept both revisions (branches, tags, commit IDs) and file paths reject ambiguous arguments unless separated with `--`:

   - When both a branch (e.g., `topic`) and a file named `topic` exist:

     ```bash
     $ git log --oneline topic
     fatal: ambiguous argument 'topic': both revision and filename
     Use '--' to separate paths from revisions, like this:
     'git <command> [<revision>...] -- [<file>...]'
     ```

     Place revisions before `--` and paths after `--`:
     - `git log --oneline topic --` inspects commits on branch `topic`.
     - `git log --oneline -- topic` inspects commits affecting the file `topic`.

   - When a path such as `"release notes.txt"` has been deleted (or only exists on another branch) and is no longer in the working tree:

     ```bash
     $ git log --oneline "release notes.txt"
     fatal: ambiguous argument 'release notes.txt': unknown revision or path not in the working tree.
     Use '--' to separate paths from revisions, like this:
     'git <command> [<revision>...] -- [<file>...]'
     ```

     Adding `--` (`git log --oneline -- "release notes.txt"`) tells Git to treat `"release notes.txt"` strictly as a pathspec.

### Reproducible Example (`"release notes.txt"` and `"sample data/"`)

Run these commands in an isolated temporary directory (setting `HOME` to a temporary path so your real `~/.gitconfig` is untouched):

```bash
WORK_DIR=$(mktemp -d)
export HOME="$WORK_DIR/home"
unset GIT_CONFIG_GLOBAL
mkdir -p "$HOME" "$WORK_DIR/repo"
cd "$WORK_DIR/repo"

git init -b main

# Commit without identity first (when auto-detection is disabled with user.useConfigOnly=true)
# prints:
#   *** Please tell me who you are.
#   Run
#     git config --global user.email "you@example.com"
#     git config --global user.name "Your Name"

git config --global user.email "student@example.invalid"
git config --global user.name "Course Student"

# Commit A
printf "alpha\n" > notes.txt
git add notes.txt
git commit -m "Commit A: add notes.txt"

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

# Create a file and directory whose names contain spaces
printf "v1\n" > "release notes.txt"
mkdir "sample data"
printf "row1\n" > "sample data/item.txt"

# Stage both quoted paths with --
git add -- "release notes.txt" "sample data/"
git status --porcelain
```

Expected `git status --porcelain` output (Git itself quotes paths containing spaces):

```text
A  "release notes.txt"
A  "sample data/item.txt"
```

Commit only `"release notes.txt"` using `--` and quotes, then commit `"sample data/"`:

```bash
git commit -m "Commit D: add release notes" -- "release notes.txt"
git status --porcelain
# A  "sample data/item.txt"

git commit -m "Commit E: add sample data" -- "sample data/"
git status --porcelain
# (empty: working tree clean)

git log --oneline --decorate main -- "release notes.txt" "sample data/"
```

Expected `git log --oneline --decorate main -- "release notes.txt" "sample data/"` output:

```text
<hash-E> (HEAD -> main) Commit E: add sample data
<hash-D> Commit D: add release notes
```

