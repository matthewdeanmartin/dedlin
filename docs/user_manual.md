# Command language

Dedlin commands follow one main pattern:

```text
[range] COMMAND [arguments]
```

Examples:

```text
1,10 LIST
3 INSERT hello
8,12 DELETE
REPLACE cat dog
20,22 MOVE 1
```

## Ranges

Ranges are 1-based.

- `1` means line 1
- `1,5` means lines 1 through 5
- `,5` means lines 1 through 5
- `.` means the current line
- `$` means the last line

In interactive mode, a bare number such as `7` means **edit line 7**.

## Arguments

Arguments after the command are split on spaces unless you quote them.

```text
SEARCH walrus
REPLACE Arctic "Polar regions"
REPLACE don't "do not"
REPLACE unwanted ""
```

- Quotes only count at the start of an argument, so `don't` needs none.
- Inside double quotes, write `\"` for a quote and `\\` for a backslash. Other backslashes are ordinary, so `C:\temp\new.ed` works.
- Inside single quotes everything is literal.
- `INSERT` and `EDIT` take the rest of the line as is, including any quotes.

## Display commands

| Command | What it does |
| --- | --- |
| `LIST` | Show a range of lines |
| `PAGE` | Show the next page of lines |
| `SEARCH text` | Show matching lines |
| `JUMPTO text` | Go to the first matching line |
| `LOOKAROUND text` | Show matching lines with the lines around them |
| `SPELL` | Show spelling suggestions |
| `CURRENT` | Move the current line marker |

## Editing commands

| Command | What it does |
| --- | --- |
| `INSERT` | Insert new lines |
| `EDIT` | Replace a line interactively or inline |
| `DELETE` | Remove a range |
| `REPLACE from to` | Replace text in a range |
| `LOREM` | Insert generated placeholder text |

Examples:

```text
2 INSERT hello
10 EDIT Updated heading
15,18 DELETE
1,20 REPLACE draft final
1,50 LOREM
```

## Reordering commands

| Command | What it does |
| --- | --- |
| `COPY target` | Copy a range to another location |
| `MOVE target` | Move a range to another location |
| `SORT` | Sort a range alphabetically |
| `REVERSE` | Reverse a range |
| `SHUFFLE` | Shuffle a range |

Examples:

```text
2,3 COPY 10
20,22 MOVE 1
SORT
REVERSE
SHUFFLE
```

## String-shaping commands

These commands act on each line in a range, or on the whole buffer without one.

| Command | What it does |
| --- | --- |
| `TITLE` | Title-case the line |
| `SWAPCASE` | Flip upper/lower case |
| `CASEFOLD` | Case-fold the line |
| `CAPITALIZE` | Capitalize the first character |
| `UPPER` | Uppercase the line |
| `LOWER` | Lowercase the line |
| `EXPANDTABS width` | Expand tabs to spaces |
| `RJUST width` | Right-justify the line |
| `LJUST width` | Left-justify the line |
| `CENTER width` | Center the line |
| `RSTRIP` | Remove trailing whitespace |
| `LSTRIP` | Remove leading whitespace |
| `STRIP` | Remove leading and trailing whitespace |

## Session and file commands

| Command | What it does |
| --- | --- |
| `SAVE` | Save the current file |
| `WRITE` | Save the current file |
| `EXIT` | Save and exit |
| `QUIT` | Exit. Asks about unsaved changes, or discards them with a warning in a script |
| `UNDO` | Undo the last change. Run it again to bring the change back |
| `REDO` | Repeat the previous command from history |
| `HISTORY` | Show the command history |
| `MACRO file.ed` | Run commands from a macro file against the current session |
| `HELP` | Show built-in help text |
| `EXPORT` | Render the buffer as Markdown to an `.html` file next to the original |

## Comments and blank lines

Blank lines do nothing. Lines that start with `#` are treated as comments, which is especially useful in macro files.
