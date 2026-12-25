"""
Easter egg. Vim mode is user hostile, but it does have a way out: the one vim has.
"""

from dataclasses import dataclass

INTERRUPTED = "Type  :qa!  and press <Enter> to abandon all changes and exit Vim"


@dataclass(frozen=True)
class VimAction:
    """What to do about something typed in vim mode"""

    message: str = ""
    save: bool = False
    leave: bool = False


def interpret(text: str, dirty: bool, has_file: bool) -> VimAction:
    """Decide how vim would react.

    Args:
        text (str): What the user typed
        dirty (bool): Whether there are unsaved changes
        has_file (bool): Whether there is a file to save to

    Returns:
        VimAction: The reaction
    """
    typed = text.strip()
    if typed in (":q!", ":qa!", ":quit!", "ZQ"):
        return VimAction(leave=True)
    if typed in (":q", ":qa", ":quit"):
        if dirty:
            return VimAction("E37: No write since last change (add ! to override)")
        return VimAction(leave=True)
    if typed in (":w", ":w!", ":write", ":wq", ":wq!", ":x", "ZZ"):
        if not has_file:
            return VimAction("E32: No file name")
        return VimAction(save=True, leave=typed not in (":w", ":w!", ":write"))
    if typed.lstrip(":").lower().startswith("help"):
        return VimAction("E149: Sorry, no help for you")
    return VimAction(f"E492: Not an editor command: {typed.lstrip(':')}")
