"""
Insert and edit for documents
"""

from typing import Generator, Iterable

from dedlin.line_editor import LineEditor, split_pasted

TEXT_EDITOR = LineEditor()
"""Shared by INSERT and EDIT, and separate from commands so up-arrow doesn't mix the two."""


def input_with_prefill(prompt: str, default: str = "") -> str:
    """Show prompt and prefill input text with default value.

    Args:
        prompt (str): The prompt
        default (str): The default. Defaults to "".

    Returns:
        str: The input, on one line even if several were pasted
    """
    return " ".join(split_pasted(TEXT_EDITOR.read(prompt, default)))


class SimpleInputter:
    """Get input from the user

    Implements StringGeneratorProtocol
    """

    def __init__(self) -> None:
        """Set up the inputter"""
        self.prompt: str = ""
        self.default: str = ""

    def generate(
        self,
    ) -> Generator[str, None, None]:
        """Get lines until the user presses Ctrl-C or Ctrl-D.

        Returns:
            Generator[str, None, None]: The input
        """
        while True:
            try:
                response = TEXT_EDITOR.read(self.prompt, self.default)
            except KeyboardInterrupt, EOFError:
                return
            yield from split_pasted(response)


class InMemoryInputter:
    """Get input from the user

    Implements StringGeneratorProtocol
    """

    def __init__(self, lines: Iterable[str]) -> None:
        """Set up the inputter.
        Args:
            lines (Iterable[str]): The lines
        """
        self.prompt: str = ""
        self.default: str = ""
        self.lines = lines

    def generate(
        self,
    ) -> Generator[str, None, None]:
        """Yield the predefined lines.

        Returns:
            Generator[str, None, None]: The input
        """
        yield from self.lines


class PrefillInputter:
    """Get input from the user, used for Edit

    Implements StringGeneratorProtocol
    """

    def __init__(self) -> None:
        """Set up the inputter"""
        self.prompt: str = "* "
        self.default: str = ""

    def generate(
        self,
    ) -> Generator[str, None, None]:
        """Let the user edit the default text.

        Yields nothing on Ctrl-C or Ctrl-D, which means leave the line alone.

        Returns:
            Generator[str, None, None]: The input
        """
        try:
            value = input_with_prefill(self.prompt, self.default)
        except KeyboardInterrupt, EOFError:
            return
        yield value
