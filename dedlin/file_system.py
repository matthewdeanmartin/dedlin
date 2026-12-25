"""
Class for reading and writing lines to disk.

This could be document lines or macro lines.
"""

import os
from pathlib import Path
from typing import Optional

from dedlin.tools.export import export_markdown


def read_or_create_file(path: Optional[Path]) -> list[str]:
    """Attempt to read file, create if it doesn't exist.

    Args:
        path (Optional[Path]): The path

    Returns:
        list[str]: The lines
    """

    if path:
        if not path.exists():
            with open(str(path.absolute()), "w", encoding="utf-8"):
                pass
        lines = read_file(path)
    else:
        lines = []
    return lines


def read_file(path: Optional[Path]) -> list[str]:
    """Read a file and return a list_doc of lines.

    Args:
        path (Optional[Path]): The path

    Returns:
        list[str]: The lines
    """
    if path is None:
        return []
    with open(str(path), encoding="utf-8") as file:
        return [line.rstrip("\r\n") for line in file]


def detect_line_break(path: Path) -> str:
    """Find the line break a file already uses, so saving doesn't change every line.

    Args:
        path (Path): The path

    Returns:
        str: The most common line break, or the platform's own if there are none
    """
    data = path.read_bytes() if path.exists() else b""
    windows = data.count(b"\r\n")
    unix = data.count(b"\n") - windows
    if windows == unix:
        return "\r\n" if windows else os.linesep
    return "\r\n" if windows > unix else "\n"


def save_and_overwrite(path: Path, lines: list[str], preferred_line_break: str) -> None:
    """Save a file and overwrite it.

    Args:
        path (Path): The path
        lines (list[str]): The lines
        preferred_line_break (str): The preferred line break

    Raises:
        TypeError: If there is no file path
    """
    if not path:
        raise TypeError("No file path")
    # Encode first. If that fails, the original is still there.
    data = "".join(line + preferred_line_break for line in lines).encode("utf-8")
    path.write_bytes(data)


def export_path(path: Path) -> Path:
    """Where the HTML version of a file goes.

    Args:
        path (Path): The path of the document

    Returns:
        Path: The path of the HTML file

    Raises:
        ValueError: If the document is already HTML, since the export would replace it
    """
    if path.suffix.lower() in (".html", ".htm"):
        raise ValueError(f"{path.name} is already HTML, exporting would overwrite it")
    return path.with_suffix(".html")


def export(path: Path, lines: list[str], preferred_line_break: str) -> Path:
    """Render lines as markdown to an HTML file next to the document.

    Args:
        path (Path): The path of the document, which is not changed
        lines (list[str]): The lines
        preferred_line_break (str): The preferred line break

    Returns:
        Path: The path of the HTML file
    """
    target = export_path(path)
    target.write_text(export_markdown(lines, "\n"), encoding="utf-8", newline=preferred_line_break)
    return target
