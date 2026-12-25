# Installation

Dedlin requires **Python 3.13 or newer**.

## Install as a user tool

If you already use `uv`, install Dedlin as a standalone CLI tool:

```bash
uv tool install dedlin
```

You can also use `pipx`:

```bash
pipx install dedlin
```

## Run it

Open a file in place:

```bash
dedlin notes.txt
```

If the file does not exist yet, Dedlin creates it for you.

## Docker

You can also run the published container image:

```powershell
docker run --rm -it -v "${PWD}/:/app" ghcr.io/matthewdeanmartin/dedlin:latest file.txt
```

## CLI options

```text
usage: dedlin [-h] [--version] [-e] [--halt-on-error] [--promptless-quit] [--vim-mode] [-v]
              [--blind-mode] [--headless] [--untrusted] [--dry-run] [--diff]
              {edit,exec,macro,stream} ...

Dedlin. An improved version of the edlin.
`dedlin FILE` is short for `dedlin edit FILE`.

positional arguments:
  {edit,exec,macro,stream}
                        Subcommands
    edit                Start an interactive session
    exec                Run inline commands
    macro               Run a macro file
    stream              Read from stdin, process, write to stdout

options:
  -h, --help            show this help message and exit
  --version             show program's version number and exit
  -e, --echo            Echo commands.
  --halt-on-error       End program on error.
  --promptless-quit     Skip prompt on quit, and discard unsaved changes.
  --vim-mode            User hostile, no feedback.
  -v, --verbose         Displaying all debugging info.
  --blind-mode          Optimize for blind users (experimental).
  --headless            Run without interactive prompts.
  --untrusted           Only let the user change the file named on the command line.
                        Disables EXPORT, TRANSFER, MACRO, CRASH, PRINT.
  --dry-run             Prevent actual file modification and print a unified diff to stdout instead.
  --diff                Print a unified diff of the changes made at the end of the session.
```
