"""
Manage history on file system
"""

import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Optional

STATE_DIR_VARIABLE = "DEDLIN_STATE_DIR"

MAX_HISTORY_BYTES = 512 * 1024
"""When history.ed would pass this size it becomes history.old.ed, so the total is at most twice this."""


def user_state_dir() -> Path:
    """Folder for history and recovery files, following the convention of each platform.

    Returns:
        Path: The folder, which might not exist yet
    """
    override = os.environ.get(STATE_DIR_VARIABLE)
    if override:
        return Path(override)
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA")
        return (Path(base) if base else Path.home() / "AppData" / "Local") / "dedlin"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "dedlin"
    base = os.environ.get("XDG_STATE_HOME")
    return (Path(base) if base else Path.home() / ".local" / "state") / "dedlin"


def private_opener(path: str, flags: int) -> int:
    """Create files that only the user can read. History can contain document text.

    Args:
        path (str): The path
        flags (int): The flags

    Returns:
        int: The file descriptor
    """
    return os.open(path, flags, 0o600)


class HistoryLog:
    """Records commands in a history file of limited size"""

    def __init__(self, persist: bool = True, max_bytes: int = MAX_HISTORY_BYTES) -> None:
        """Initialize the history log.

        Args:
            persist (bool): Whether to persist the history. Defaults to True.
            max_bytes (int): Size at which the history file is rotated.
        """
        self.persist = persist
        self.max_bytes = max_bytes
        self.history_file: Optional[Path] = user_state_dir() / "history.ed" if persist else None
        self.started = False

    @property
    def history_file_string(self) -> str:
        """String representation of the history file.

        Returns:
            str: The string representation
        """
        return str(self.history_file.absolute()) if self.history_file else ""

    def write_command_to_history_file(self, command: str, preferred_line_break: str) -> None:
        """
        Write a command to the history file.

        Args:
            command (str): The command
            preferred_line_break (str): The preferred line break
        """
        if not self.persist or self.history_file is None:
            return
        text = command + preferred_line_break
        if not self.started:
            text = f"# Session started {datetime.now():%Y-%m-%d %H:%M:%S}{preferred_line_break}{text}"
        data = text.encode("utf-8", errors="replace")
        if len(data) > self.max_bytes:
            return
        try:
            self.history_file.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            if self.history_file.exists() and self.history_file.stat().st_size + len(data) > self.max_bytes:
                self.history_file.replace(self.history_file.with_name("history.old.ed"))
            with open(self.history_file, "ab", opener=private_opener) as file_handle:
                file_handle.write(data)
            self.started = True
        except OSError:
            # Losing history is no reason to lose the user's edits.
            self.persist = False
