"""Optional diagnostic hook; preserve the original subprocess timeout on capture errors."""

import subprocess
from collections.abc import Callable
from typing import TypeVar

Result = TypeVar("Result")


def preserve_timeout(
    operation: Callable[[], Result],
    capture: Callable[[subprocess.TimeoutExpired], None],
) -> Result:
    try:
        return operation()
    except subprocess.TimeoutExpired as timeout:
        try:
            capture(timeout)
        except Exception as capture_error:  # Diagnostics must never replace the primary timeout.
            timeout.add_note(
                f"Diagnostic capture failed: {type(capture_error).__name__}: {capture_error}"
            )
        raise
