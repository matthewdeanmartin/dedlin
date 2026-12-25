"""Make the output of the program more readable."""

from typing import Optional

from rich.console import Console
from rich.syntax import Syntax


class RichPrinter:
    """Make the output of the program more readable."""

    def __init__(self) -> None:
        """Set up initial state"""
        self.console = Console()

    def print(self, text: str, end: str = "\n", start_line: int = 0) -> None:
        """Highlight document lines, and print anything else as is.

        Args:
            text (str): The text to print
            end (str): The end. Defaults to newline.
            start_line (int): The line number, or 0 if this isn't a line of the document. Defaults to 0.
        """
        if start_line > 0:
            # Syntax always ends its own line. Without word wrap it would cut off long lines.
            syntax = Syntax(text, "python", line_numbers=True, start_line=start_line, word_wrap=True)
            self.console.print(syntax, end="")
        else:
            # Messages can contain [brackets], which are not markup, and paths, which should not be broken up.
            self.console.print(text, end=end, markup=False, highlight=False, soft_wrap=True)


rich_printer = RichPrinter()


def printer(text: Optional[str], end: str = "\n", start_line: int = 0) -> None:
    """Print text to standard out.

    Args:
        text (Optional[str]): The text to print
        end (str): The end. Defaults to newline.
        start_line (int): The start line. Defaults to 0.
    """
    rich_printer.print(text or "", end=end, start_line=start_line)
