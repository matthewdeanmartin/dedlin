"""Questions to ask before leaving, and signal handling."""

import signal

from dedlin.line_editor import is_interactive


def ask(question: str, choices: str, fallback: str) -> str:
    """Ask a question until one of the choices is given.

    Args:
        question (str): The question
        choices (str): Acceptable first letters, e.g. "yn"
        fallback (str): The answer for a blank line, Ctrl-C or Ctrl-D

    Returns:
        str: One letter from the choices
    """
    while True:
        try:
            answer = input(question).strip().lower()
        except EOFError, KeyboardInterrupt:
            return fallback
        if not answer:
            return fallback
        if answer[0] in choices:
            return answer[0]


def confirm_exit() -> bool:
    """Ask if the user meant to exit.

    Returns:
        bool: True if the user wants to exit
    """
    return ask("Do you really want to exit? (y/n): ", "yn", "n") == "y"


def ask_about_unsaved_changes() -> str:
    """Ask what to do with unsaved changes.

    Returns:
        str: "y" to save, "n" to discard, "c" to keep editing
    """
    # Nobody can answer when input is a pipe that ran dry, and asking again would never end.
    fallback = "c" if is_interactive() else "n"
    return ask("Save changes before quitting? [y]es, [n]o (discard), [c]ancel: ", "ync", fallback)


def setup_signal_handlers() -> None:
    """Make Ctrl-Break on Windows act like Ctrl-C, instead of killing the editor."""
    if hasattr(signal, "SIGBREAK"):
        signal.signal(signal.SIGBREAK, signal.default_int_handler)
