"""
Abstract document class.
"""

import logging
import random
from typing import Any, Generator, Optional

import icontract
from pydantic.dataclasses import dataclass

import dedlin.tools.lorem_data as lorem_data
import dedlin.tools.spelling_overlay as spelling_overlay
from dedlin.basic_types import LineRange, Phrases, StringGeneratorProtocol
from dedlin.utils.exceptions import DedlinException

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class EditStatus:
    """Status of edit operation"""

    can_edit_again: bool
    line_edited: Optional[int]
    text: Optional[str]


# noinspection PyShadowingBuiltins
# pylint: disable=redefined-builtin
def print(*args: Any, **kwargs: Any) -> None:
    """Discourage accidental usage of print.

    Args:
        *args: The args
        **kwargs: The kwargs

    Raises:
        DedlinException: Don't call UI from here.
    """
    raise DedlinException("Don't call UI from here.")


# What does current line mean when there are 0 lines anyhow? Allow 0 or 1.
# print(self.current_line) is None and
@icontract.invariant(lambda self: all("\n" not in line and "\r" not in line for line in self.lines))
@icontract.invariant(
    # and not self.lines <-- I'd have to update current line this on every .append()
    lambda self: 1 <= self.current_line <= len(self.lines) + 1 or self.current_line in (0, 1),
    "Current line must be a valid line",
)
class Document:
    """Abstract document with as few input/output concerns as possible"""

    def __init__(
        self,
        insert_inputter: StringGeneratorProtocol,
        edit_inputter: StringGeneratorProtocol,
        lines: list[str],
    ) -> None:
        """Set up initial state.

        Args:
            insert_inputter (StringGeneratorProtocol): The inputter for insert
            edit_inputter (StringGeneratorProtocol): The inputter for edit
            lines (list[str]): The lines
        """
        self.insert_inputter = insert_inputter
        self.edit_inputter = edit_inputter
        self.lines: list[str] = lines
        self.current_line: int = 1 if lines else 0
        self.previous_lines = lines.copy()
        self.previous_current_line = 0
        self.dirty = False

    def list_doc(self, line_range: Optional[LineRange] = None) -> Generator[tuple[int, str, str], None, None]:
        """Display lines specified by range, do not advance current line.

        Args:
            line_range (Optional[LineRange]): The range. Defaults to None.

        Raises:
            ValueError: If line_range is invalid

        Returns:
            Generator[tuple[int, str, str], None, None]: The lines
        """
        if line_range is None or line_range.start == 0 or line_range.end == 0:
            # everything, not an arbitrary cutoff
            line_range = LineRange(1, len(self.lines) - 1)

        # self.current_line = line_range.start

        # slice handles the case where the range is beyond the end of the document
        line_number = line_range.start
        for line_text in self.lines[line_range.to_slice()]:
            # lines never end in a newline
            yield line_number, line_text, "\n"
            line_number += 1

            # tiny inefficiency here
            # if self.current_line >= len(self.lines):
            #     break
            # self.current_line += 1

    def search(
        self, line_range: LineRange, value: str, case_sensitive: bool = False
    ) -> Generator[tuple[int, str, str], None, None]:
        """Display lines that have value in line.

        Args:
            line_range (LineRange): The range
            value (str): The value
            case_sensitive (bool): Case sensitivity. Defaults to False.

        Returns:
            Generator[tuple[int, str, str], None, None]: The lines
        """
        if not case_sensitive:
            value = value.upper()

        line_number = line_range.start
        for line_text in self.lines[line_range.start - 1 : line_range.end]:
            if value in line_text.upper():
                yield line_number, line_text, "\n"
            line_number += 1

    def jumpto(
        self, line_range: LineRange, value: str, case_sensitive: bool = False
    ) -> Generator[tuple[int, str, str], None, None]:
        """Jump to the first occurrence of a value.

        Args:
            line_range (LineRange): The range
            value (str): The value
            case_sensitive (bool): Case sensitivity. Defaults to False.

        Returns:
            Generator[tuple[int, str, str], None, None]: The lines
        """
        if not case_sensitive:
            value = value.upper()

        line_number = line_range.start
        for line_text in self.lines[line_range.start - 1 : line_range.end]:
            if value in line_text.upper():
                self.current_line = line_number
                yield line_number, line_text, "\n"
                return
            line_number += 1

    def lookaround(
        self, line_range: LineRange, value: str, case_sensitive: bool = False
    ) -> Generator[tuple[int, str, str], None, None]:
        """Search and display context around matches.

        Args:
            line_range (LineRange): The range
            value (str): The value
            case_sensitive (bool): Case sensitivity. Defaults to False.

        Returns:
            Generator[tuple[int, str, str], None, None]: The lines
        """
        if not case_sensitive:
            value = value.upper()

        context_lines = 2
        matches = []

        line_number = line_range.start
        for line_text in self.lines[line_range.start - 1 : line_range.end]:
            if value in line_text.upper():
                matches.append(line_number)
            line_number += 1

        if not matches:
            return

        last_yielded = 0
        for match_num in matches:
            start_context = max(line_range.start, match_num - context_lines)
            end_context = min(line_range.end, match_num + context_lines)

            if 0 < last_yielded < start_context - 1:
                yield 0, "---", "\n"

            # Avoid re-yielding lines we already yielded in overlapping contexts
            actual_start = max(start_context, last_yielded + 1)

            for ln in range(actual_start, end_context + 1):
                yield ln, self.lines[ln - 1], "\n"
                last_yielded = ln

    def spread(
        self,
        line_range: Optional[LineRange],
        parts: tuple[str, ...],
    ) -> None:
        """Spread phrases across existing line range.

        Args:
            line_range (Optional[LineRange]): The range
            parts (tuple[str, ...]): The parts
        """
        if not line_range:
            line_range = LineRange(1, 0)
        if line_range.start > len(self.lines):
            raise ValueError(f"Can't edit line {line_range.start}, there are only {len(self.lines)}")

        self.backup()
        for index, line_text in zip(range(line_range.start - 1, len(self.lines)), parts, strict=False):
            self.lines[index] = line_text
            self.dirty = True  # this is ugly
            self.current_line = index + 1

    def replace(
        self,
        line_range: Optional[LineRange],
        target: str,
        replacement: str,
    ) -> Generator[tuple[int, str, str], None, None]:
        """Replace target with replacement in lines.

        Args:
            line_range (Optional[LineRange]): The range
            target (str): The target
            replacement (str): The replacement

        Returns:
            Generator[tuple[int, str, str], None, None]: The lines
        """

        if not line_range:
            line_range = LineRange(1, len(self.lines) - 1)

        backed_up = False
        for line_number, line_text in enumerate(self.lines[line_range.to_slice()], start=line_range.start):
            if target in line_text:
                if not backed_up:
                    self.backup()
                    backed_up = True
                line_text = line_text.replace(target, replacement)
                self.lines[line_number - 1] = line_text
                self.dirty = True  # this is ugly
                yield line_number, line_text, "\n"
            self.current_line = line_number

    def page(self, page_size: int = 5) -> Generator[tuple[int, str, str], None, None]:
        """Display lines in pages.

        Args:
            page_size (int): The page size. Defaults to 5.

        Returns:
            Generator[tuple[int, str, str], None, None]: The lines
        """

        # TODO: add asterix to new current line
        for line_text in self.lines[self.current_line - 1 : self.current_line + page_size - 1]:
            yield self.current_line, line_text, "\n"
            self.current_line += 1
            if self.current_line - 1 >= len(self.lines):
                break

        # repair if necessary
        self.current_line = min(self.current_line, len(self.lines))

    def spell(self, line_range: LineRange) -> Generator[tuple[int, str, str], None, None]:
        """Show spelling errors in range.

        Args:
            line_range (LineRange): The range

        Returns:
            Generator[tuple[int, str, str], None, None]: The lines
        """

        # reset current line to start of range.
        self.current_line = line_range.start
        for line_text in self.lines[line_range.start - 1 : line_range.end]:
            end = "" if line_text[:-1] == "\n" else "\n"
            yield self.current_line, spelling_overlay.check(line_text), end
            self.current_line += 1

    def copy(self, line_range: Optional[LineRange], target_line: int) -> None:
        """Copy lines to target_line.

        Args:
            line_range (Optional[LineRange]): The range
            target_line (int): The target line
        """
        if not line_range:
            line_range = LineRange(1, len(self.lines) - 1)

        self.check_target(target_line)
        to_copy = self.lines[line_range.start - 1 : line_range.end].copy()
        # doesn't seem efficient but no obvious built-in way to do this
        self.backup()
        self.lines = self.lines[0 : target_line - 1] + to_copy + self.lines[target_line - 1 :]
        self.dirty = True  # this is ugly
        self.current_line = target_line
        logger.debug(f"Copied {line_range} to {target_line}")

    def check_target(self, target_line: int) -> None:
        """Check that lines can be put at target_line.

        Args:
            target_line (int): The target line

        Raises:
            ValueError: If the target is outside the document
        """
        if not 1 <= target_line <= len(self.lines) + 1:
            raise ValueError(f"Target line {target_line} is not between 1 and {len(self.lines) + 1}")

    def move(self, line_range: Optional[LineRange], target_line: int) -> None:
        """Move lines to target_line.

        Args:
            line_range (Optional[LineRange]): The range
            target_line (int): The target line
        """
        if not line_range:
            raise ValueError("Must specify line range to move")
        if line_range.start <= target_line <= line_range.end:
            raise ValueError("Cannot move lines within the same range")

        self.check_target(target_line)
        to_move = self.lines[line_range.to_slice()]

        if not len(to_move) == line_range.count():
            raise ValueError("Wrong range.")

        self.backup()

        if target_line > line_range.end:
            # Moving back
            new_lines = (
                self.lines[: line_range.start - 1]
                + self.lines[line_range.end : target_line - 1]
                + to_move
                + self.lines[target_line - 1 :]
            )
        elif target_line < line_range.start:
            # Moving forward
            new_lines = (
                self.lines[: target_line - 1]
                + to_move
                + self.lines[target_line - 1 : line_range.start - 1]
                + self.lines[line_range.end :]
            )
        else:
            # This should be covered by the validation above, but just in case
            raise ValueError("Invalid target line for move")

        self.lines = new_lines
        self.dirty = True
        self.current_line = target_line
        logger.debug(f"Moving {line_range} to {target_line}")

    @icontract.ensure(
        lambda self: len(self.previous_lines) >= len(self.lines), "Lines should shrink or stay the same after delete"
    )
    def delete(self, line_range: Optional[LineRange] = None) -> bool:
        """Delete lines.

        Args:
            line_range (Optional[LineRange]): The range. Defaults to None.

        Returns:
            bool: True if successful
        """
        if not self.lines:
            logger.debug("No lines to delete")
            return False

        if not line_range:
            line_range = LineRange(1, len(self.lines) - 1)
        if line_range.end > len(self.lines):
            raise ValueError(
                f"Can't delete lines {line_range.start} to {line_range.end}, there are only {len(self.lines)}"
            )

        self.backup()
        del self.lines[line_range.to_slice()]
        self.dirty = True  # this is ugly

        self.current_line = min(self.current_line, len(self.lines))

        logger.debug(f"Deleted {line_range}")
        return True

    def edit(self, line_number: int) -> EditStatus:
        """Edit line.

        Args:
            line_number (int): The line number

        Raises:
            ValueError: If line_number is negative or beyond the end of the document

        Returns:
            EditStatus: The status
        """
        if line_number - 1 < 0:
            raise ValueError("Can't edit negative row.")
        if line_number - 1 >= len(self.lines):
            raise ValueError(f"Can't edit line {line_number}, there are only {len(self.lines)}")

        line_text = self.lines[line_number - 1]

        # BUG this is creating a closure and I think we can
        # pass a ref to doc e.g. generate(self) that will not
        # end up with a reference to a static, past state of the prompt and line number
        input_generator = self.edit_inputter.generate()
        try:
            self.edit_inputter.prompt = f"  {line_number} : "
            self.edit_inputter.default = line_text
            new_line = next(input_generator)
        except StopIteration:
            logger.debug("Didn't get an input, nothing changed.")
            return EditStatus(can_edit_again=False, text=None, line_edited=None)
        except KeyboardInterrupt:
            logger.warning("\nCancelling out of edit, line not changed.")
            return EditStatus(can_edit_again=False, text=None, line_edited=None)

        if new_line is None:
            logger.warning("\nCancelling out of edit, line not changed.")
            return EditStatus(can_edit_again=False, text=None, line_edited=None)

        self.backup()
        self.lines[line_number - 1] = new_line
        self.dirty = True  # this is ugly
        self.current_line = line_number
        logger.debug(f"Edited {line_number}")
        if self.current_line >= len(self.lines):
            logger.debug("Went beyond end of document, signalling nothing more to edit")
            return EditStatus(can_edit_again=False, text=new_line, line_edited=self.current_line)
        return EditStatus(can_edit_again=True, text=new_line, line_edited=self.current_line)

    def push(self, line_number: int, lines: list[str]) -> None:
        """Noninteractively insert line or lines.

        Args:
            line_number (int): The line number
            lines (list[str]): The lines
        """
        self.backup()
        line_number = min(line_number, len(self.lines) + 1)
        for line in lines:
            self.lines.insert(line_number - 1, line)
            self.dirty = True  # this is ugly
            self.current_line = line_number
            line_number += 1
            logger.debug(f"Pushed at {line_number}")

    def insert(
        self,
        line_number: int,
        phrases: Optional[Phrases] = None,
    ) -> Phrases:
        """Insert a new line at line_number.

        Args:
            line_number (int): The line number
            phrases (Optional[Phrases]): The phrases. Defaults to None.

        Returns:
            Phrases: The phrases
        """
        if line_number < 1:
            logger.debug("Autofixing negative line number")
            line_number = 1
        elif line_number > len(self.lines) + 1:
            logger.debug("Autofixing line number beyond end")
            line_number = len(self.lines) + 1

        if phrases:
            self.backup()
            for phrase in phrases.as_list():
                self.lines.insert(line_number - 1, phrase)
                self.dirty = True
                self.current_line = line_number + 1
                line_number += 1
            # HACK: if you don't do this, sequential scripted INSERT skip lines.
            self.current_line -= 1
            return phrases

        user_input_text: Optional[str] = "GO!"
        accumulated_lines: list[str] = []
        input_generator = self.insert_inputter.generate()
        while user_input_text is not None:
            prompt = f"  {line_number} : "
            self.insert_inputter.prompt = prompt
            try:
                user_input_text = next(input_generator)
            except KeyboardInterrupt:
                user_input_text = None
            except StopIteration:
                user_input_text = None
            if user_input_text is not None:
                if not accumulated_lines:
                    self.backup()
                accumulated_lines.append(user_input_text)
                self.lines.insert(line_number - 1, user_input_text)
                self.dirty = True  # this is ugly
                self.current_line = line_number
                line_number += 1
        logger.debug(f"Inserted at {line_number}")
        return Phrases(tuple(accumulated_lines))

    def lorem(self, line_range: Optional[LineRange]) -> None:
        """Add lorem ipsum to lines.

        Args:
            line_range (Optional[LineRange]): The range.
        """
        if not line_range:
            line_range = LineRange(1, len(lorem_data.LOREM_IPSUM) - 1)

        self.backup()

        lines_to_generate = line_range.count()
        start_line = min(line_range.start, len(self.lines) + 1)

        for i in range(lines_to_generate):
            text = lorem_data.LOREM_IPSUM[i % len(lorem_data.LOREM_IPSUM)]
            self.lines.insert(start_line - 1 + i, text)
            self.dirty = True
            self.current_line = start_line + i

        logger.debug(f"Generated {lines_to_generate} lines")

    def undo(self) -> None:
        """Undo last change. Undo again to bring the change back."""
        if self.lines != self.previous_lines:
            self.dirty = True
        self.lines, self.previous_lines = self.previous_lines, self.lines
        self.current_line, self.previous_current_line = self.previous_current_line, self.current_line
        self.current_line = max(1, min(self.current_line, len(self.lines)))
        logger.debug("Undid last step")

    def replace_range(self, line_range: Optional[LineRange], new_lines: list[str]) -> None:
        """Swap a range of lines for new ones, as one change that can be undone.

        Args:
            line_range (Optional[LineRange]): The range. None means the whole document.
            new_lines (list[str]): The new lines
        """
        self.backup()
        self.lines[line_range.to_slice() if line_range else slice(None)] = new_lines
        self.dirty = self.dirty or self.lines != self.previous_lines

    def get_range(self, line_range: Optional[LineRange]) -> list[str]:
        """Copy a range of lines.

        Args:
            line_range (Optional[LineRange]): The range. None means the whole document.

        Returns:
            list[str]: The lines
        """
        return self.lines[line_range.to_slice() if line_range else slice(None)]

    def sort(self, line_range: Optional[LineRange] = None) -> None:
        """Sort lines

        Args:
            line_range (Optional[LineRange]): The range. Defaults to the whole document.
        """
        self.replace_range(line_range, sorted(self.get_range(line_range)))
        logger.debug("Sorted")

    def reverse(self, line_range: Optional[LineRange] = None) -> None:
        """Reverse lines

        Args:
            line_range (Optional[LineRange]): The range. Defaults to the whole document.
        """
        self.replace_range(line_range, self.get_range(line_range)[::-1])
        logger.debug("Reversed")

    def shuffle(self, line_range: Optional[LineRange] = None) -> None:
        """Shuffle lines

        Args:
            line_range (Optional[LineRange]): The range. Defaults to the whole document.
        """
        lines = self.get_range(line_range)
        random.shuffle(lines)
        self.replace_range(line_range, lines)
        logger.debug("Shuffled")

    def backup(self) -> None:
        """Backup current state"""
        # TODO: call a mutator method instead of assigning to self.previous_lines
        self.previous_lines = self.lines.copy()
        self.previous_current_line = self.current_line

    def print(self, line_range: Optional[LineRange]) -> Generator[tuple[int, str, str], None, None]:
        """For handing lines off to a print() function.

        Args:
            line_range (Optional[LineRange]): The range.

        Returns:
            Generator[tuple[int, str, str], None, None]: The lines
        """
        if not line_range:
            # empty generator
            yield from []
        else:
            line_number = line_range.start
            for line in self.lines[line_range.start - 1 : line_range.end]:
                if line.endswith("\n"):
                    line = line[:-1]
                    end = "\n"
                else:
                    end = ""
                yield line_number, line, end
                line_number += 1
