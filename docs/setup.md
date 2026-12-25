# Setup

Dedlin starts with a file and a current line. Most commands either show lines, change lines, or move lines around.

## Start a session

```bash
dedlin notes.txt
```

At startup, Dedlin opens `notes.txt` and shows a prompt for commands.

## Basic model

- Lines are numbered from **1**
- A range such as `3,7` means lines 3 through 7
- `.` means the current line
- `$` means the last line in the document
- Commands are case-insensitive
- Quoted phrases keep spaces together

Examples:

```text
1,10 LIST
1,20 SEARCH "todo item"
REPLACE draft final
20,25 MOVE 5
```

## Saving and leaving

- `SAVE` writes the current file
- `WRITE` is accepted as a save command
- `EXIT` saves and exits
- `QUIT` exits, and if the document changed, it can ask before saving

## Output modes

- Opening a `.py` file enables richer terminal output
- `--echo` prints cleaned-up commands as they run
- `--blind-mode` favors spoken-friendly output and enables echoing

## Command history

Dedlin records commands, including the text you insert, in `history.ed`. This makes it easy to inspect or replay past editing sessions.

| Platform | Folder |
| --- | --- |
| Windows | `%LOCALAPPDATA%\dedlin` |
| Mac | `~/Library/Application Support/dedlin` |
| Linux | `$XDG_STATE_HOME/dedlin`, or `~/.local/state/dedlin` |

Set `DEDLIN_STATE_DIR` to use another folder. At 512 KB the file becomes `history.old.ed`, replacing the previous one, so history never takes more than 1 MB.

If Dedlin crashes, your file is left alone and unsaved work goes to the `recovery` folder in the same place.

## Untrusted users

`--untrusted` limits a session to the file named on the command line. It disables `MACRO`, `EXPORT` and everything else that could touch another file, and saving under another name.

```bash
dedlin --untrusted notes.txt
```

It limits what Dedlin's own commands can do. It is not a sandbox.
