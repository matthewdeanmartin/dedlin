"""
Main code.

Handles UI and links command parser to the document object


"""

import difflib
import logging
import shutil
import sys
from datetime import datetime
from pathlib import Path
from typing import Optional

import dedlin.file_system as file_system
import dedlin.text.help_text as help_text
from dedlin import vim_mode
from dedlin.basic_types import (
    Command,
    CommandGeneratorProtocol,
    Commands,
    LineRange,
    NullPrinter,
    Phrases,
    Printable,
    StringGeneratorProtocol,
)
from dedlin.command_sources import CommandGenerator
from dedlin.document import Document
from dedlin.history_feature import HistoryLog, user_state_dir
from dedlin.line_editor import is_interactive
from dedlin.string_comands import process_strings
from dedlin.tools.info_bar import display_info
from dedlin.ui_exit import (
    ask,
    ask_about_unsaved_changes,
    confirm_exit,
    setup_signal_handlers,
)
from dedlin.utils.exceptions import DedlinException

logger = logging.getLogger(__name__)
MAX_MACRO_DEPTH = 3

NOT_REPEATABLE = (Commands.COMMENT, Commands.EMPTY, Commands.NOOP, Commands.UNKNOWN, Commands.HISTORY)
"""REDO skips these to find the last command that did something"""

HIGH_TRUST_TOOLS = [
    Commands.EXPORT,  # Writes a file not specified in startup
    Commands.TRANSFER,  # Read arbitrary files
    Commands.MACRO,  # Read/Write arbitrary files
    Commands.CRASH,  # Halts application
    Commands.PRINT,  # Either prints to device or to new file (unimplemented)
]


class Dedlin:
    """Application for Dedlin

    This class consumes clean command objects and calls the thing.

    This is a command dispatcher.
    https://en.wikipedia.org/wiki/Command_pattern
    """

    def __init__(
        self,
        inputter: CommandGeneratorProtocol,  # OR Union[InMemoryCommandGenerator, CommandGenerator]
        insert_document_inputter: StringGeneratorProtocol,  # or Union[InMemoryInputter,....]
        edit_document_inputter: StringGeneratorProtocol,  # Union[PrefillInputter
        outputter: Printable,  # Callable[[Optional[str], str], None],  # Printable,
        headless: bool = False,
        disabled_commands: Optional[list[Commands]] = None,
        untrusted_user: bool = False,
        history: bool = True,
        dry_run: bool = False,
        diff: bool = False,
        stream_output: bool = False,
    ) -> None:
        """Set up initial state and some dependency injection.

        Args:
            inputter (CommandGeneratorProtocol): The inputter
            insert_document_inputter (StringGeneratorProtocol): The insert document inputter
            edit_document_inputter (StringGeneratorProtocol): The edit document inputter
            outputter (Printable): The outputter
            headless (bool): Whether to run headless. Defaults to False.
            disabled_commands (Optional[list[Commands]]): The disabled commands. Defaults to None.
            untrusted_user (bool): Whether the user is untrusted. Defaults to False.
            history (bool): Whether to save history. Defaults to True.
            dry_run (bool): Whether to perform a dry run. Defaults to False.
            diff (bool): Whether to print a diff. Defaults to False.
            stream_output (bool): Whether to print the final document to stdout. Defaults to False.
        """

        self.disabled_commands = list(disabled_commands or [])
        """Disable list of commands for any reason"""

        self.untrusted_user = untrusted_user
        """Disable saving to file by script argument"""

        self.dry_run = dry_run
        """Prevent saving and show unified diff instead"""

        self.diff = diff
        """Show unified diff on save or exit"""

        self.stream_output = stream_output
        """Print the final document to stdout"""

        # Autoconfigure untrusted_user mode
        if self.untrusted_user:
            self.disabled_commands += HIGH_TRUST_TOOLS

        self.command_inputter = inputter
        self.insert_document_inputter = insert_document_inputter
        self.edit_document_inputter = edit_document_inputter
        self.command_outputter: Printable = outputter
        self.document_outputter: Printable = outputter

        self.doc: Optional[Document] = None
        self.original_lines: list[str] = []

        self.halt_on_error = headless  # Halt if headless.
        """Stop on errors, useful for macros."""

        self.failures = 0
        """How many commands could not be done. Headless runs turn this into an exit code."""

        self.exit_code = 0
        """Set by the command line entry point once the session is over"""

        self.quit_safety = True
        """Disable checking document.dirty on quit. Useful for unit tests."""

        self.quiet = False
        """Suppress most output, except from commands specifically for outputting to the screen."""
        if stream_output:
            self.quiet = True

        self.vim_mode = False
        """Like quiet, except let's really try to make it unpleasant to learn and use"""

        self.echo = False
        """Write cleaned up text of command to screen"""

        self.verbose = False
        """Write logging to screen, even if quiet or vim mode is enabled"""

        self.blind_mode = False
        """Assume user can't see at all"""

        self.headless = headless
        """No interactive features"""

        self.preferred_line_break = "\n"

        self.file_path: Optional[Path] = None
        self.history: list[Command] = []
        self.history_log = HistoryLog(persist=history)
        self.macro_file_name: Optional[Path] = None
        self.macro_stack: list[Path] = []

    def entry_point(
        self,
        file_name: Optional[str] = None,
        macro_file_name: Optional[str] = None,
        initial_lines: Optional[list[str]] = None,
    ) -> int:
        """Entry point for Dedlin.

        Args:
            file_name (Optional[str]): The file name. Defaults to None.
            macro_file_name (Optional[str]): The macro file name. Defaults to None.
            initial_lines (Optional[list[str]]): The initial lines to edit. Defaults to None.

        Returns:
            int: The exit code
        """
        if self.headless and not file_name and initial_lines is None:
            raise TypeError("Headless mode requires a file name or initial lines")
        if self.untrusted_user and not file_name and initial_lines is None:
            raise TypeError("Untrusted user mode requires a file name")

        if self.headless:
            # The joke needs a person to suffer it. A script would just get stuck.
            self.vim_mode = False
        else:
            setup_signal_handlers()
        if self.vim_mode:
            self.halt_on_error = False
            print("Vim mode enabled, feedback, help and quitting disabled.")

        if self.vim_mode or self.quiet:
            self.echo = False
            self.command_outputter = NullPrinter()

        self.macro_file_name = Path(macro_file_name).resolve() if macro_file_name else None
        self.file_path = Path(file_name) if file_name else None
        if self.file_path:
            self.feedback(f"Editing {self.file_path.absolute()}")

        if self.file_path:
            self.preferred_line_break = file_system.detect_line_break(self.file_path)
        lines = file_system.read_or_create_file(self.file_path) if initial_lines is None else initial_lines.copy()
        self.original_lines = lines.copy()

        self.doc = Document(
            insert_inputter=self.insert_document_inputter,
            edit_inputter=self.edit_document_inputter,
            lines=lines,
        )
        self.command_inputter.prompt = " * "
        exit_code = self.run_command_source(self.command_inputter, active_macro=self.macro_file_name)

        if self.diff or self.dry_run:
            self.print_diff()

        if self.headless and self.doc.dirty and not (self.stream_output or self.dry_run):
            self.feedback("Warning: unsaved changes were discarded, use SAVE or EXIT to keep them")
        if exit_code:
            return exit_code
        return 1 if self.headless and self.failures else 0

    def run_command_source(
        self, command_inputter: CommandGeneratorProtocol, active_macro: Optional[Path] = None
    ) -> Optional[int]:
        """Run commands from a command source until it finishes or exits the app."""
        if self.doc is None:
            raise TypeError("Document not initialized")

        active_macro_path = active_macro.resolve() if active_macro else None
        if active_macro_path is not None:
            self.macro_stack.append(active_macro_path)

        command_generator = command_inputter.generate()
        try:
            while True:
                command_inputter.document_length = len(self.doc.lines)
                command_inputter.current_line = self.doc.current_line
                try:
                    command = next(command_generator)
                except StopIteration:
                    return None
                except (KeyboardInterrupt, EOFError) as interruption:
                    if self.headless or self.macro_stack:
                        raise
                    if self.leave_on_interruption(isinstance(interruption, EOFError)):
                        return 0
                    # An exception ends a generator, so carry on with a new one.
                    command_generator = command_inputter.generate()
                    continue

                try:
                    exit_code = self.execute_command(command)
                except KeyboardInterrupt:
                    if self.headless or self.macro_stack:
                        raise
                    self.feedback("Interrupted")
                    exit_code = None
                except ValueError as error:
                    # The command made no sense, e.g. `1 COPY banana`. That's not a crash.
                    self.fail_command(str(error))
                    exit_code = None
                if exit_code is not None:
                    return exit_code

                # Not every command leaves this in range, e.g. `99 SPELL`
                self.doc.current_line = max(0, min(self.doc.current_line, len(self.doc.lines)))

                self.feedback(self.status_message())
        finally:
            if active_macro_path is not None:
                self.macro_stack.pop()

    def leave_on_interruption(self, end_of_input: bool) -> bool:
        """Decide if Ctrl-C or Ctrl-D at the command prompt ends the session.

        Args:
            end_of_input (bool): True for Ctrl-D or a pipe that ran dry, False for Ctrl-C

        Returns:
            bool: True to end the session
        """
        if self.doc is None:
            raise TypeError("Document not initialized")
        if self.vim_mode and is_interactive():
            self.document_outputter(vim_mode.INTERRUPTED)
            return False
        if self.doc.dirty or end_of_input:
            return self.can_quit()
        return confirm_exit()

    def can_quit(self) -> bool:
        """Make sure that unsaved changes are saved, or that nobody wants them.

        Returns:
            bool: True if it is fine to quit
        """
        if self.doc is None:
            raise TypeError("Document not initialized")
        if self.headless or self.dry_run or not self.quit_safety or not self.doc.dirty:
            return True
        answer = ask_about_unsaved_changes()
        if answer == "y":
            return self.save_document()
        if answer == "n":
            self.feedback("Changes discarded")
        return answer == "n"

    def execute_vim_command(self, text: str) -> Optional[int]:
        """Respond the way vim would. This is the only way out of vim mode.

        Args:
            text (str): What the user typed

        Returns:
            Optional[int]: The exit code if the app should stop
        """
        if self.doc is None:
            raise TypeError("Document not initialized")
        action = vim_mode.interpret(text, dirty=self.doc.dirty, has_file=self.file_path is not None)
        if action.save:
            if not self.save_document():
                return None
            size = sum(len((line + self.preferred_line_break).encode("utf-8")) for line in self.doc.lines)
            self.document_outputter(f'"{self.file_path}" {len(self.doc.lines)}L, {size}B written')
        if action.message:
            self.document_outputter(action.message)
        return 0 if action.leave else None

    def execute_command(self, command: Optional[Command]) -> Optional[int]:
        """Execute one parsed command. Returns an exit code when the app should stop."""
        if self.doc is None:
            raise TypeError("Document not initialized")

        if command is None:
            self.feedback("Unknown command")
            self.feedback(f"Invalid command {command}")
            return None

        if command.command in self.disabled_commands:
            self.failures += 1
            self.feedback(f"{command.command.name} is disabled")
            if self.headless:
                raise DedlinException(f"{command.command.name} is disabled")
            return None

        if not command.validate():
            self.feedback(f"Invalid command {command}")

        if self.vim_mode and command.command in (Commands.UNKNOWN, Commands.QUIT, Commands.EXIT, Commands.HELP):
            return self.execute_vim_command(command.original_text or command.command.name)

        if command.command == Commands.REDO:
            previous = next((old for old in reversed(self.history) if old.command not in NOT_REPEATABLE), None)
            if previous is None:
                self.feedback("Nothing to redo, not enough history")
                return None
            command = previous

        # What the user is about to type isn't known yet, so that is logged afterwards
        asks_for_text = command.command in (Commands.INSERT, Commands.EDIT) and not (
            command.phrases and command.phrases.parts
        )
        if not asks_for_text:
            self.log_history(command)
        self.echo_if_needed(command.format())

        if command.command == Commands.HISTORY:
            for history_command in self.history:
                self.feedback(history_command.format(), no_comment=True)
        elif command.command in (Commands.EMPTY, Commands.NOOP, Commands.COMMENT):
            pass
        elif command.command == Commands.LIST and command.line_range:
            for line_number, line, end in self.doc.list_doc(command.line_range):
                self.document_outputter(line, end=end, start_line=line_number)
        elif command.command == Commands.PAGE:
            page_size = 5
            if not self.headless and not self.macro_stack:
                term_size = shutil.get_terminal_size((80, 24))
                page_size = max(5, term_size.lines - 3)
            for line_number, line, end in self.doc.page(page_size):
                self.document_outputter(line, end=end, start_line=line_number)
        elif command.command == Commands.SPELL and command.line_range:
            for line_number, line, end in self.doc.spell(command.line_range):
                self.document_outputter(line, end=end, start_line=line_number)
        elif command.command == Commands.PRINT:
            for line_number, line, end in self.doc.print(command.line_range):
                self.document_outputter(line, end=end, start_line=line_number)
        elif command.command == Commands.DELETE and command.line_range:
            if self.doc.delete(command.line_range):
                self.feedback(f"Deleted lines {command.line_range.start} to {command.line_range.end}")
            else:
                self.feedback("Could not delete")
        elif command.command in (Commands.WRITE, Commands.SAVE):
            self.save_document(command.phrases)
        elif command.command in (Commands.EXIT, Commands.QUIT):
            if command.command == Commands.QUIT:
                return 0 if self.can_quit() else None
            if not self.stream_output and not self.save_document(command.phrases):
                # Leaving now would lose the changes. A script can't stay, so it fails instead.
                return 1 if self.headless else None
            return 0
        elif command.command == Commands.INSERT:
            line_number = command.line_range.start if command.line_range else 1
            if asks_for_text:
                self.feedback("Control C to exit insert mode")
            inserted = self.doc.insert(line_number, command.phrases)
            if asks_for_text and inserted.parts:
                rewritten_history = Command(
                    command=Commands.INSERT,
                    phrases=inserted,
                    line_range=command.line_range,
                    original_text=command.original_text,
                )
                self.log_history(rewritten_history)
        elif command.command == Commands.PUSH and command.phrases and command.line_range:
            line_number = command.line_range.start if command.line_range else 1
            self.doc.push(line_number, command.phrases.as_list())
        elif command.command == Commands.COPY and command.phrases and command.line_range and command.phrases.first:
            self.doc.copy(command.line_range, int(command.phrases.first))
            self.feedback("Copied")
        elif command.command == Commands.MOVE and command.phrases and command.line_range and command.phrases.first:
            self.doc.move(command.line_range, int(command.phrases.first))
            self.feedback("Moved")
        elif command.command == Commands.EDIT:
            if command.phrases and command.phrases.parts:
                self.doc.spread(command.line_range, command.phrases.parts)
            else:
                self.feedback("Control C to exit edit mode")
                edit_line_number: int = command.line_range.start if command.line_range else 1
                can_continue = True
                while can_continue:
                    edit_status = self.doc.edit(edit_line_number)
                    can_continue = edit_status.can_edit_again
                    if can_continue and edit_status.line_edited:
                        edit_line_number = edit_status.line_edited + 1

                    if edit_status.text is not None and edit_status.line_edited is not None:
                        self.log_history(
                            Command(
                                command=Commands.EDIT,
                                line_range=LineRange(start=edit_status.line_edited, offset=0),
                                phrases=Phrases(parts=(edit_status.text,)),
                            )
                        )

                self.command_outputter("")
        elif command.command == Commands.SEARCH and command.line_range and command.phrases and command.phrases.first:
            for line_number, text, end in self.doc.search(command.line_range, value=command.phrases.first):
                self.document_outputter(text, end=end, start_line=line_number)
        elif command.command == Commands.JUMPTO and command.line_range and command.phrases and command.phrases.first:
            for line_number, text, end in self.doc.jumpto(command.line_range, value=command.phrases.first):
                self.document_outputter(text, end=end, start_line=line_number)
        elif (
            command.command == Commands.LOOKAROUND and command.line_range and command.phrases and command.phrases.first
        ):
            for line_number, text, end in self.doc.lookaround(command.line_range, value=command.phrases.first):
                self.document_outputter(text, end=end, start_line=line_number)
        elif command.command == Commands.INFO:
            for info, end in display_info(self.doc):
                self.document_outputter(info, end)
        elif (
            command.command == Commands.REPLACE
            and command.phrases
            and command.line_range
            and command.phrases.first is not None
            and command.phrases.second is not None
        ):
            self.feedback("Replacing")
            for line_number, line, end in self.doc.replace(
                command.line_range,
                target=command.phrases.first,
                replacement=command.phrases.second,
            ):
                self.document_outputter(line, end=end, start_line=line_number)
        elif command.command == Commands.LOREM:
            self.doc.lorem(command.line_range)
        elif command.command == Commands.UNDO:
            self.doc.undo()
            self.feedback("Undone")
        elif command.command == Commands.SORT:
            self.doc.sort(command.line_range)
            self.feedback("Sorted")
        elif command.command == Commands.REVERSE:
            self.doc.reverse(command.line_range)
            self.feedback("Reversed")
        elif command.command == Commands.SHUFFLE:
            self.doc.shuffle(command.line_range)
            self.feedback("Shuffled")
        elif command.command == Commands.CURRENT and command.line_range:
            self.doc.current_line = command.line_range.start
        elif command.command == Commands.MACRO:
            return self.run_macro(command)
        elif command.command == Commands.CRASH:
            raise DedlinException("Crashing")
        elif command.command == Commands.HELP:
            if not command.phrases or command.phrases.first is None:
                self.feedback(help_text.HELP_TEXT)
            elif command.phrases.first.upper() == "ALL":
                for text in help_text.SPECIFIC_HELP.values():
                    self.feedback("")
                    self.feedback(text)
            elif command.phrases.first.upper() in help_text.SPECIFIC_HELP:
                self.feedback(help_text.SPECIFIC_HELP[command.phrases.first.upper()])
            else:
                self.feedback("Don't have help for that category")
        elif command.command == Commands.EXPORT:
            self.export_document()
        elif command.command in (
            Commands.TITLE,
            Commands.SWAPCASE,
            Commands.CASEFOLD,
            Commands.CAPITALIZE,
            Commands.UPPER,
            Commands.LOWER,
            Commands.EXPANDTABS,
            Commands.RJUST,
            Commands.LJUST,
            Commands.CENTER,
            Commands.RSTRIP,
            Commands.LSTRIP,
            Commands.STRIP,
        ):
            changed_lines = self.doc.get_range(command.line_range)
            process_strings(changed_lines, command)
            self.doc.replace_range(command.line_range, changed_lines)
        elif command.command == Commands.UNKNOWN:
            self.fail_command(f"Unknown command {command.original_text}, type HELP for help")
        else:
            self.fail_command(f"Can't do {command.command.name}, something is missing or it isn't supported")

        return None

    def resolve_macro_path(self, macro_file_name: str) -> Path:
        """Resolve macro paths relative to the active macro, then the working directory."""
        candidate = Path(macro_file_name).expanduser()
        if candidate.is_absolute():
            return candidate.resolve()

        base_dir = self.macro_stack[-1].parent if self.macro_stack else Path.cwd()
        return (base_dir / candidate).resolve()

    def run_macro(self, command: Command) -> Optional[int]:
        """Run another command stream from a macro file."""
        macro_file_name = command.phrases.first if command.phrases else None
        if not macro_file_name:
            self.fail_command("MACRO requires a file path")
            return None

        macro_path = self.resolve_macro_path(macro_file_name)
        if macro_path in self.macro_stack:
            chain = " -> ".join(str(path) for path in [*self.macro_stack, macro_path])
            self.fail_command(f"Macro recursion detected: {chain}")
            return None
        if len(self.macro_stack) >= MAX_MACRO_DEPTH:
            self.fail_command(f"Macro nesting limit reached ({MAX_MACRO_DEPTH}): {macro_path}")
            return None
        if not macro_path.exists() or not macro_path.is_file():
            self.fail_command(f"Macro file not found: {macro_path}")
            return None

        macro_inputter = CommandGenerator(macro_path)
        return self.run_command_source(macro_inputter, active_macro=macro_path)

    def fail_command(self, message: str) -> None:
        """Report a command failure and halt in headless flows."""
        self.failures += 1
        self.feedback(message)
        if self.halt_on_error:
            raise DedlinException(message)
        if self.quiet:
            print(f"dedlin: {message}", file=sys.stderr)

    def export_document(self) -> None:
        """Write the document as HTML, next to the original."""
        if self.doc is None:
            raise TypeError("Document not initialized")
        if not self.file_path:
            self.fail_command("EXPORT needs a file name, use SAVE first")
            return
        target = file_system.export_path(self.file_path)
        if self.dry_run:
            self.feedback(f"Dry run: skipping export to {target}")
            return
        if target.exists() and not self.headless and ask(f"Overwrite {target}? (y/n): ", "yn", "n") == "n":
            self.feedback("Not exported")
            return
        file_system.export(self.file_path, self.doc.lines, self.preferred_line_break)
        self.feedback(f"Exported to {target}")

    def status_message(self) -> str:
        """Build the status line shown after each command."""
        if self.doc is None:
            raise TypeError("Document not initialized")

        if self.blind_mode or self.headless:
            return f"Current line {self.doc.current_line} of {len(self.doc.lines)}"
        return f"--- Current line is {self.doc.current_line}, {len(self.doc.lines)} lines total ---"

    def log_history(self, command: Command) -> None:
        """Log a command to the history.

        Args:
            command (Command): The command
        """
        self.history.append(command)
        if self.history:
            self.history_log.write_command_to_history_file(command.format(), self.preferred_line_break)

    def feedback(self, string: str, end: str = "\n", no_comment: bool = False) -> None:
        """Output feedback to the user.

        Args:
            string (str): The string to output
            end (str): The end string. Defaults to "\n".
            no_comment (bool): If True, don't log to history. Defaults to False.
        """
        if not no_comment:
            # prevent infinite loop for HISTORY command
            comment = Command(command=Commands.COMMENT, comment=string)
            self.log_history(command=comment)

        if not (self.vim_mode or self.quiet):
            self.command_outputter(string, end)
            return

        if self.verbose:
            logger.info(string)

    def echo_if_needed(self, string: str, end: str = "\n") -> None:
        """Echos a string to the outputter if needed.

        Args:
            string (str): The string
            end (str): The end string. Defaults to "\n".
        """
        if self.echo and not (self.vim_mode or self.quiet):
            self.command_outputter(string, end)

        if self.verbose:
            logger.info(string)

    def print_diff(self) -> None:
        """Print a unified diff of the original vs current document lines."""
        if not self.doc:
            return

        diff = difflib.unified_diff(
            [line + "\n" for line in self.original_lines],
            [line + "\n" for line in self.doc.lines],
            fromfile=str(self.file_path) if self.file_path else "original",
            tofile=str(self.file_path) if self.file_path else "modified",
        )
        sys.stdout.writelines(diff)

    def save_document(self, phrases: Optional[Phrases] = None) -> bool:
        """Save the document to the file.

        Args:
            phrases (Optional[Phrases]): The phrases. Defaults to None.

        Returns:
            bool: False if the document could not be saved
        """
        if not self.doc:
            self.fail_command("Document not initialized, can't save")
            return False

        file_path = self.file_path
        # Untrusted users can't pick where to save
        if file_path is None and not self.untrusted_user:
            if phrases is not None and phrases.first:
                file_path = Path(phrases.first)
            elif not self.headless:
                try:
                    name = input("Please specify file name (blank to cancel): ").strip()
                except EOFError, KeyboardInterrupt:
                    name = ""
                file_path = Path(name) if name else None

        if file_path is None:
            self.fail_command("No file name specified, can't save")
            return False
        if file_path.is_dir():
            self.fail_command(f"{file_path} is a folder, can't save")
            return False

        if self.dry_run:
            self.feedback("Dry run: skipping save_document")
            return True

        try:
            file_system.save_and_overwrite(file_path, self.doc.lines, self.preferred_line_break)
        except OSError as error:
            self.fail_command(f"Can't save: {error}")
            return False
        self.file_path = file_path
        self.doc.dirty = False
        return True

    def save_macro(self) -> None:
        """Save the document to the file"""

        file_system.save_and_overwrite(
            Path("history.ed"),
            [_.original_text for _ in self.history if _.original_text is not None],
            self.preferred_line_break,
        )

    def final_report(self) -> None:
        """Print out the final report"""
        if self.stream_output and self.doc is not None:
            sys.stdout.writelines(line + "\n" for line in self.doc.lines)
            return

        if self.history and self.history_log.persist:
            self.feedback(f"History saved to {self.history_log.history_file_string}")

    def save_recovery_copy(self) -> Optional[Path]:
        """After a crash, keep unsaved work without touching the original file.

        Returns:
            Optional[Path]: Where the copy is, or None if there was nothing to keep
        """
        if self.headless or self.dry_run or self.doc is None or not self.doc.dirty:
            return None
        name = self.file_path.name if self.file_path else "untitled.txt"
        recovery_file = user_state_dir() / "recovery" / f"{datetime.now():%Y%m%d-%H%M%S}-{name}"
        recovery_file.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        file_system.save_and_overwrite(recovery_file, self.doc.lines, self.preferred_line_break)
        return recovery_file
