"""Make text editor hypothetically usable while blind."""

import importlib
import logging
from typing import Any, Optional

from dedlin.outputters.plain import plain_printer

logger = logging.getLogger(__name__)

NO_VOICE = (
    "Can't speak, so here is text for your screen reader instead. For speech, install dedlin with the voice extra."
)


class TalkingPrinter:
    """Speak, or show text when speech isn't available. Never say nothing."""

    def __init__(self) -> None:
        """Set up initial state. The voice only starts when there is something to say."""
        self.engine: Any = None
        self.started = False

    def start(self) -> None:
        """Try to start the voice, and say so if there is none"""
        self.started = True
        # pylint: disable=broad-except
        try:
            self.engine = importlib.import_module("pyttsx3").init()
        except Exception as error:
            # Either pyttsx3 isn't installed, or it is and the computer has no voices.
            logger.info("No voice: %s", error)
            plain_printer(NO_VOICE)

    def print(self, text: str, end: str = "\n", start_line: int = 0) -> None:
        """Speak.

        Args:
            text (str): The text to print
            end (str): The end, for text that is shown. Defaults to newline.
            start_line (int): The start line. Defaults to 0.
        """
        if not self.started:
            self.start()
        if self.engine is None:
            plain_printer(text, end=end, start_line=start_line)
            return
        self.engine.say(f"line {start_line}: {text}" if start_line > 0 else text)
        self.engine.runAndWait()


talking_printer = TalkingPrinter()


def printer(text: Optional[str], end: str = "\n", start_line: int = 0) -> None:
    """Speak.

    Args:
        text (Optional[str]): The text to print
        end (str): The end. Defaults to newline.
        start_line (int): The start line. Defaults to 0.
    """
    talking_printer.print(text or "", end=end, start_line=start_line)
