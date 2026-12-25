# Easter eggs and modes

Dedlin has a few extra behaviors beyond the basic line editor workflow.

## `--vim-mode`

This is the deliberately hostile mode. Dedlin suppresses helpful feedback, and `QUIT`, `EXIT` and `HELP` are not editor commands.

```bash
dedlin notes.txt --vim-mode
```

Use it if you want the old-school, unforgiving feel.

Spoiler: you leave it the way you leave vim, with `:q`, `:q!`, `:wq`, `:x`, `ZZ` or `ZQ`. Scripts are spared, since the mode only applies to interactive sessions.

## `--blind-mode`

This experimental mode favors speech-friendly output and turns on command echoing.

```bash
dedlin notes.txt --blind-mode
```

## Splash screen

Normal interactive startup shows a retro ASCII-art title screen. It is skipped for blind mode.

## Rich output for Python files

When you open a `.py` file, Dedlin switches to a richer terminal printer instead of the plain text outputter.

## History files

Dedlin logs commands to a [history file](setup.md#command-history), which is handy if you want to inspect how a session unfolded or reuse past commands.
