"""A process-scoped Windows automatic-idle-sleep request, not a power-plan edit.

This does not prevent manual sleep, alter display/lock behaviour or touch any
firewall setting. Windows releases the thread request when the process exits.
"""

import os
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import cast

_WINDOWS = os.name == "nt"


def _windows_api() -> Callable[[int], int]:
    import ctypes

    # WinDLL exists only on Windows; the platform guard remains at the caller.
    api = ctypes.WinDLL("kernel32", use_last_error=True).SetThreadExecutionState  # type: ignore[attr-defined]
    api.argtypes = [ctypes.c_uint]
    api.restype = ctypes.c_uint
    return cast(Callable[[int], int], api)


@contextmanager
def keep_awake() -> Iterator[None]:
    if not _WINDOWS:
        yield
        return
    api = _windows_api()
    # CONTINUOUS | SYSTEM_REQUIRED. DISPLAY_REQUIRED is deliberately absent.
    if not api(0x80000001):
        raise OSError("Windows rejected the temporary idle-sleep request")
    try:
        yield
    finally:
        api(0x80000000)
