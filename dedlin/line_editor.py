"""
The one place that knows how to edit text inside a single line.

prompt_toolkit does the real work, and behaves the same on Windows, Mac and Linux.
Input that is not a terminal (pipes, CI) falls back to plain input().
"""

import re
import sys
from typing import Any, Optional

from prompt_toolkit import PromptSession


def is_interactive() -> bool:
    """Check if a person at a terminal is on the other end.

    Returns:
        bool: True if both input and output are terminals
    """
    return sys.stdin is not None and sys.stdin.isatty() and sys.stdout is not None and sys.stdout.isatty()


def split_pasted(text: str) -> list[str]:
    """Split text on line breaks, because a paste can contain many lines.

    Args:
        text (str): The text

    Returns:
        list[str]: One or more lines, none with a line break
    """
    return re.split(r"\r\n|\r|\n", text)


class LineEditor:
    """Edits one line at a time. Each editor remembers its own up-arrow history."""

    def __init__(self, **session_options: Any) -> None:
        """Set up the editor. The terminal isn't touched until the first read.

        Args:
            **session_options (Any): Options for prompt_toolkit's PromptSession
        """
        self.session_options = session_options
        self.session: Optional[PromptSession[str]] = None

    def read(self, prompt: str, default: str = "") -> str:
        """Read a line, starting from the default text.

        Ctrl-C raises KeyboardInterrupt and Ctrl-D raises EOFError.

        Args:
            prompt (str): The prompt
            default (str): Text to prefill, ready for editing. Defaults to "".

        Returns:
            str: What the user entered
        """
        if not is_interactive():
            return input(prompt)
        if self.session is None:
            self.session = PromptSession(**self.session_options)
        return self.session.prompt(prompt, default=default)
