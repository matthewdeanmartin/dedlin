"""Dedlin.

An improved version of the edlin.
"""

import argparse
import logging
import logging.config
import sys
import traceback
from pathlib import Path

from dedlin.__about__ import __version__
from dedlin.command_sources import (
    CommandGenerator,
    InteractiveGenerator,
    StringCommandGenerator,
)
from dedlin.document_sources import PrefillInputter, SimpleInputter
from dedlin.flash import title_screen
from dedlin.logging_utils import configure_logging
from dedlin.main import HIGH_TRUST_TOOLS, Dedlin
from dedlin.outputters import rich_output, talking_outputter
from dedlin.outputters.plain import plain_printer
from dedlin.utils.exceptions import DedlinException

logger = logging.getLogger(__name__)


SUBCOMMANDS = ("edit", "exec", "macro", "stream")


def add_global_options(parser: argparse.ArgumentParser, is_subcommand: bool = False) -> None:
    """Add options that work both before and after the subcommand.

    Args:
        parser (argparse.ArgumentParser): The parser
        is_subcommand (bool): Subcommands must not reset options given earlier. Defaults to False.
    """

    def flag(*names: str, text: str) -> None:
        """Add one on/off option.

        Args:
            *names (str): The names
            text (str): The help text
        """
        default = argparse.SUPPRESS if is_subcommand else False
        parser.add_argument(*names, action="store_true", default=default, help=text)

    flag("-e", "--echo", text="Echo commands.")
    flag("--halt-on-error", text="End program on error.")
    flag("--promptless-quit", text="Skip prompt on quit, and discard unsaved changes.")
    flag("--vim-mode", text="User hostile, no feedback.")
    flag("-v", "--verbose", text="Displaying all debugging info.")
    flag("--blind-mode", text="Optimize for blind users (experimental).")
    flag("--headless", text="Run without interactive prompts.")
    flag(
        "--untrusted",
        text="Only let the user change the file named on the command line.\n"
        f"Disables {', '.join(command.name for command in HIGH_TRUST_TOOLS)}.",
    )
    flag("--dry-run", text="Prevent actual file modification and print a unified diff to stdout instead.")
    flag("--diff", text="Print a unified diff of the changes made at the end of the session.")


def build_parser() -> argparse.ArgumentParser:
    """Define the command line.

    Returns:
        argparse.ArgumentParser: The parser
    """
    parser = argparse.ArgumentParser(
        prog="dedlin",
        description="Dedlin. An improved version of the edlin.\n`dedlin FILE` is short for `dedlin edit FILE`.",
        formatter_class=argparse.RawTextHelpFormatter,
    )
    parser.add_argument("--version", action="version", version=__version__)
    add_global_options(parser)
    subparsers = parser.add_subparsers(dest="subcommand", help="Subcommands")

    def subcommand(name: str, text: str) -> argparse.ArgumentParser:
        """Add a subcommand.

        Args:
            name (str): The name
            text (str): The help text

        Returns:
            argparse.ArgumentParser: The parser of the subcommand
        """
        subparser = subparsers.add_parser(name, help=text, formatter_class=argparse.RawTextHelpFormatter)
        add_global_options(subparser, is_subcommand=True)
        return subparser

    parser_edit = subcommand("edit", "Start an interactive session")
    parser_edit.add_argument("file", nargs="?", help="File to edit")

    parser_exec = subcommand("exec", "Run inline commands")
    parser_exec.add_argument("file", help="File to edit")
    parser_exec.add_argument("-c", "--command", action="append", required=True, help="Command to run, repeatable")

    parser_macro = subcommand("macro", "Run a macro file")
    parser_macro.add_argument("macro_file", help="Macro file to run")
    parser_macro.add_argument("file", help="File to edit")

    parser_stream = subcommand("stream", "Read from stdin, process, write to stdout")
    parser_stream.add_argument("-c", "--command", action="append", required=True, help="Command to run, repeatable")
    return parser


def parse_arguments(argv: list[str]) -> argparse.Namespace:
    """Parse the command line, where the edit subcommand is optional.

    Args:
        argv (list[str]): The arguments, without the program name

    Returns:
        argparse.Namespace: The parsed arguments
    """
    parser = build_parser()
    # No global option takes a value, so the first other word is the subcommand or a file.
    first_word = next((index for index, word in enumerate(argv) if not word.startswith("-")), None)
    if first_word is not None and argv[first_word] not in SUBCOMMANDS:
        argv = [*argv[:first_word], "edit", *argv[first_word:]]
    args = parser.parse_args(argv)
    if args.subcommand is None:
        args.subcommand = "edit"
        args.file = None
    if args.subcommand == "edit" and not args.file and (args.untrusted or args.headless):
        parser.error("--untrusted and --headless need a file name")
    return args


def main() -> None:
    """Main function."""
    dedlin = run(parse_arguments(sys.argv[1:]))
    sys.exit(dedlin.exit_code)


def run(args: argparse.Namespace) -> Dedlin:
    """Set up everything except things from command line.

    Args:
        args: The argparse parsed arguments.

    Returns:
        Dedlin: The dedlin object.
    """
    if args.verbose:
        config = configure_logging()
        logging.config.dictConfig(config)
        logger.info("Verbose mode enabled")

    # Determine command generator and headless mode
    macro_file_name = None
    headless = args.headless
    initial_lines = None
    file_name = None

    the_command_generator: InteractiveGenerator | CommandGenerator | StringCommandGenerator
    if args.subcommand == "edit":
        file_name = args.file
        the_command_generator = InteractiveGenerator()
        the_command_generator.prompt = " * "
    elif args.subcommand == "macro":
        macro_file_name = args.macro_file
        file_name = args.file
        the_command_generator = CommandGenerator(Path(macro_file_name))
        headless = True
    elif args.subcommand == "exec":
        file_name = args.file
        commands_str = "\n".join(args.command)
        the_command_generator = StringCommandGenerator(commands_str)
        headless = True
    elif args.subcommand == "stream":
        commands_str = "\n".join(args.command)
        the_command_generator = StringCommandGenerator(commands_str)
        initial_lines = sys.stdin.read().splitlines()
        headless = True
    else:
        the_command_generator = InteractiveGenerator()
        the_command_generator.prompt = " * "

    if not macro_file_name and not headless:
        title_screen(args.blind_mode)

    if args.blind_mode:
        logger.info("Blind mode. UI should talk.")
        printer = talking_outputter.printer
        args.echo = True
    elif file_name and file_name.endswith(".py"):
        logger.info("Rich mode. UI should be colorful.")
        printer = rich_output.printer
    else:
        logger.info("Plain mode. UI should be dull.")
        printer = plain_printer

    dedlin = Dedlin(
        inputter=the_command_generator,
        insert_document_inputter=SimpleInputter(),
        edit_document_inputter=PrefillInputter(),
        outputter=printer,
        headless=headless,
        untrusted_user=args.untrusted,
        dry_run=args.dry_run,
        diff=args.diff,
        stream_output=(args.subcommand == "stream"),
    )

    dedlin.halt_on_error = args.halt_on_error
    dedlin.echo = args.echo
    dedlin.quit_safety = not args.promptless_quit
    dedlin.vim_mode = args.vim_mode
    dedlin.verbose = args.verbose
    dedlin.blind_mode = args.blind_mode

    # pylint: disable=broad-except
    try:
        dedlin.exit_code = dedlin.entry_point(file_name, macro_file_name, initial_lines=initial_lines)
    except KeyboardInterrupt:
        dedlin.exit_code = 130
        report_recovery(dedlin)
    except DedlinException as the_exception:
        dedlin.exit_code = 1
        print(f"dedlin: {the_exception}", file=sys.stderr)
        report_recovery(dedlin)
    except Exception:
        dedlin.exit_code = 1
        print(traceback.format_exc(), file=sys.stderr)
        report_recovery(dedlin)
    else:
        dedlin.final_report()
    return dedlin


def report_recovery(dedlin: Dedlin) -> None:
    """After a crash, say what happened to the user's work.

    Args:
        dedlin (Dedlin): The editor that crashed
    """
    recovery_file = dedlin.save_recovery_copy()
    if recovery_file:
        print(f"Your file was not changed. Unsaved work is in {recovery_file}", file=sys.stderr)


if __name__ == "__main__":
    main()
