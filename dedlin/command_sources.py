"""
Interactive command input methods.

These handle history, syntax highlighting, and auto-suggestion.
"""

from pathlib import Path
from typing import Generator, Iterable

from prompt_toolkit.auto_suggest import AutoSuggestFromHistory
from prompt_toolkit.history import InMemoryHistory
from prompt_toolkit.lexers import PygmentsLexer
from prompt_toolkit.styles.pygments import style_from_pygments_cls
from pydantic import ValidationError
from pygments.styles import get_style_by_name

from dedlin.basic_types import Command
from dedlin.line_editor import LineEditor, split_pasted
from dedlin.parsers import parse_command
from dedlin.pygments_code import EdLexer

COMMAND_EDITOR = LineEditor(
    history=InMemoryHistory(),
    lexer=PygmentsLexer(EdLexer),
    style=style_from_pygments_cls(get_style_by_name("borland")),
    include_default_pygments_style=False,
    enable_history_search=True,
    auto_suggest=AutoSuggestFromHistory(),
)


class InteractiveGenerator:
    """Get a typed command from the user"""

    def __init__(self) -> None:
        """Initialize the generator"""
        self.current_line: int = 0
        self.document_length: int = 0
        self.prompt: str = "> "

    def generate(
        self,
    ) -> Generator[Command, None, None]:
        """Wrapper around prompt_toolkit for command input but typed.

        Returns:
            Generator[Command, None, None]: The commands
        """
        while True:
            for user_command_text in split_pasted(COMMAND_EDITOR.read(self.prompt)):
                try:
                    command = parse_command(
                        user_command_text,
                        current_line=self.current_line,
                        document_length=self.document_length,
                        headless=False,
                    )
                except ValidationError as error:
                    print(error)
                    continue
                yield command


class CommandGeneratorProtocol:
    """Protocol for command generators"""

    def __init__(self, path: Path) -> None:
        """Initialize the generator.

        Args:
            path (Path): The path
        """
        self.current_line: int = 0
        self.document_length: int = 0
        self.macro_path: Path = path
        self.prompt: str = "> "

    def generate(
        self,
    ) -> Generator[Command, None, None]:
        """Turn a file into a bunch of commands.

        Returns:
            Generator[Command, None, None]: The commands
        """
        yield from []


class CommandGenerator:
    """Get a typed command from a file"""

    def __init__(self, path: Path) -> None:
        """Initialize the generator.

        Args:
            path (Path): The path
        """
        self.current_line: int = 0
        self.document_length: int = 0
        self.macro_path: Path = path
        self.prompt: str = "> "

    def generate(
        self,
    ) -> Generator[Command, None, None]:
        """Turn a file into a bunch of commands.

        Returns:
            Generator[Command, None, None]: The commands
        """

        with open(str(self.macro_path), encoding="utf-8") as file:
            for line in file:
                command = parse_command(
                    line.strip("\n").strip("\r"),
                    current_line=self.current_line,
                    document_length=self.document_length,
                    headless=True,
                )
                # TODO : handle errors
                yield command


class InMemoryCommandGenerator:
    """A bunch of predefined commands"""

    def __init__(self, commands: Iterable[Command]) -> None:
        """Initialize the generator.

        Args:
            commands (Iterable[Command]): The commands
        """
        self.current_line: int = 0
        self.document_length: int = 0
        self.prompt: str = "> "
        self.commands: Iterable[Command] = commands

    def generate(
        self,
    ) -> Generator[Command, None, None]:
        """Return a predefined command.
        Returns:
            Generator[Command, None, None]: The commands
        """
        yield from self.commands


class StringCommandGenerator:
    """Get a typed command from a string"""

    def __init__(self, source: str) -> None:
        """Initialize the generator.

        Args:
            source (str): The source
        """
        self.source: str = source
        self.current_line: int = 0
        self.document_length: int = 0
        self.prompt: str = "> "

    def generate(
        self,
    ) -> Generator[Command, None, None]:
        """Turn a string into a bunch of commands.

        Returns:
            Generator[Command, None, None]: The commands
        """
        for line in self.source.split("\n"):
            command = parse_command(
                line.strip("\r"), current_line=self.current_line, document_length=self.document_length, headless=True
            )
            yield command
