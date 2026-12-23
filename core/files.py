"""Safe writing of output files."""

import os
import uuid
from collections.abc import Callable
from pathlib import Path


def write_safely(path: Path, write: Callable[[Path], None]) -> None:
    """Let `write` create a temporary file, and then move it to `path`.

    An existing file is only replaced once the new one is complete. Raises OSError on failure.
    """
    temporary = path.with_name(f".{path.name}.{uuid.uuid4().hex[:8]}.tmp")
    try:
        write(temporary)
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def is_same_file(first: Path, second: Path) -> bool:
    """Tell whether two paths lead to the same existing file."""
    try:
        return first.samefile(second)
    except OSError:
        return False


def explain_write_error(path: Path, error: OSError) -> str:
    """Return a message for the user."""
    if isinstance(error, PermissionError):
        reason = "It may be open in another program, or you may not have permission to write there."
    elif isinstance(error, FileNotFoundError):
        reason = "The folder does not exist."
    else:
        reason = error.strerror or "The disk may be full or unavailable."
    return f"“{path.name}” could not be saved. {reason}"
