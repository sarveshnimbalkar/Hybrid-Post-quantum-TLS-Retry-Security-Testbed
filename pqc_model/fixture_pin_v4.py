"""Bind actual selected fixture binaries and bounded Windows colocated libraries.

This inventories files, not the loaded process dependency graph. PATH/provider
modules, OS libraries and Linux dynamic-library resolution remain outside scope.
"""

import _socket
import _ssl
import hashlib
import os
import socket
import ssl
import subprocess
import sys
from collections.abc import Iterable
from pathlib import Path
from typing import Any


def collect_fingerprints(
    required_paths: Iterable[str | Path],
    library_directories: Iterable[str | Path],
    *,
    windows: bool,
) -> dict[str, str]:
    """Pure filesystem collector; absent required inputs fail closed.

    Library membership is rediscovered each time so additions/deletions, as well
    as content changes, alter the complete returned mapping.
    """
    paths = {Path(path).resolve(strict=True) for path in required_paths}
    if windows:
        for directory in library_directories:
            directory = Path(directory).resolve(strict=True)
            if not directory.is_dir():
                raise NotADirectoryError(str(directory))
            paths.update(
                path.resolve(strict=True)
                for path in directory.iterdir()
                if path.is_file() and path.suffix.lower() in (".dll", ".pyd")
            )
    result = {}
    for path in sorted(paths, key=str):
        if not path.is_file():
            raise FileNotFoundError("required runtime file is not a file: " + str(path))
        digest = hashlib.sha256()
        with path.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
        result[str(path)] = digest.hexdigest()
    return result


def _actual_paths() -> dict[str, Path]:
    # Use the exact symbol selected by the runtime, including its imported value.
    from .runtime_v3 import OPENSSL

    python_image = Path(sys.executable)
    if os.name == "nt":
        # Store Python's App Execution Alias may be unreadable. Ask the OS for
        # this process's loaded image, never infer a replacement from PATH.
        import ctypes

        kernel = ctypes.WinDLL("kernel32", use_last_error=True)  # type: ignore[attr-defined]  # Windows-only API, guarded above.
        function = kernel.GetModuleFileNameW
        function.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_uint]
        function.restype = ctypes.c_uint
        buffer = ctypes.create_unicode_buffer(32768)
        length = function(None, buffer, len(buffer))
        if not length or length >= len(buffer):
            raise OSError("cannot identify actual loaded Python process image")
        python_image = Path(buffer.value)
    return dict(
        python=python_image,
        ssl_python=Path(ssl.__file__),
        ssl_extension=Path(_ssl.__file__),
        socket_python=Path(socket.__file__),
        socket_extension=Path(_socket.__file__),
        openssl=Path(OPENSSL),
    )


def fixture_fingerprints() -> dict[str, str]:
    """No injectable production paths: inspect this interpreter and runtime tool."""
    paths = _actual_paths()
    directories = {
        paths[key].resolve(strict=True).parent for key in ("python", "openssl", "ssl_extension")
    }
    return collect_fingerprints(paths.values(), directories, windows=os.name == "nt")


def fixture_versions() -> dict[str, Any]:
    paths = _actual_paths()
    command = [str(paths["openssl"].resolve(strict=True)), "version", "-a"]
    # Run the strictly resolved local OpenSSL path with fixed arguments and no shell.
    completed = subprocess.run(command, capture_output=True, text=True, timeout=15, check=True)  # noqa: S603
    return dict(
        python=sys.version,
        python_implementation=sys.implementation.name,
        ssl_openssl=ssl.OPENSSL_VERSION,
        openssl_command=command,
        openssl_stdout=completed.stdout,
        openssl_stderr=completed.stderr,
    )


def server_runtime() -> dict[str, Any]:
    """Serializable preregistration field; compare complete mapping before runs."""
    before = fixture_fingerprints()
    versions = fixture_versions()
    if fixture_fingerprints() != before:
        raise ValueError("fixture runtime changed while recording versions")
    return dict(
        sys_executable=sys.executable,
        python_identity="Windows GetModuleFileNameW(NULL) loaded image"
        if os.name == "nt"
        else "resolved sys.executable",
        paths={name: str(path.resolve(strict=True)) for name, path in _actual_paths().items()},
        sha256=before,
        versions=versions,
        platform=os.name,
        scope="actual interpreter, ssl/socket modules, selected runtime_v3.OPENSSL; "
        "Windows immediate colocated DLL/PYD inventory only",
        unknowns=[
            "transitive loaded dependency graph",
            "OS-provided libraries",
            "provider modules and PATH libraries outside scanned directories",
            "Linux shared-library resolution and runtime-loaded libraries",
        ],
    )
