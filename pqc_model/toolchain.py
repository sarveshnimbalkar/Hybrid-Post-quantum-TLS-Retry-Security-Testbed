"""Locate TLS tools without executing them or claiming TLS capability.

PQC_CURL/PQC_OPENSSL select an exact path. Otherwise use PATH; Windows curl
prefers an advertised MSYS usr/bin candidate. Callers still verify the backend
and negotiated group at runtime.
"""

import os
from collections.abc import Mapping
from pathlib import Path


def discover_tool(
    name: str,
    *,
    environ: Mapping[str, str] | None = None,
    platform: str | None = None,
) -> Path:
    """Return an absolute Path, including a diagnostic sentinel when absent."""
    if name not in ("curl", "openssl"):
        raise ValueError("unsupported TLS tool: " + name)
    environ = os.environ if environ is None else environ
    platform = os.name if platform is None else platform
    variable = "PQC_" + name.upper()
    override = environ.get(variable)
    if override:
        return Path(override).expanduser().absolute()
    windows = platform == "nt"
    candidates: list[Path] = []
    for entry in environ.get("PATH", "").split(";" if windows else ":"):
        if not entry:
            continue
        directory = Path(entry.strip('"'))
        if (
            windows
            and name == "curl"
            and directory.name.lower() == "bin"
            and directory.parent.name.lower()
            in ("mingw64", "mingw32", "ucrt64", "clang64", "clangarm64")
        ):
            msys_curl = directory.parent.parent / "usr" / "bin" / "curl.exe"
            if msys_curl.is_file():
                candidates.append(msys_curl.absolute())
        candidate = directory / (name + ".exe" if windows else name)
        if candidate.is_file() and (windows or os.access(candidate, os.X_OK)):
            candidates.append(candidate.absolute())
    if windows and name == "curl":
        # PATH advertises the installation; no fixed drive or MSYS root needed.
        candidates.sort(
            key=lambda p: (p.parent.name.lower(), p.parent.parent.name.lower()) != ("bin", "usr")
        )
    if candidates:
        return candidates[0]
    # Preserve Path.is_file() skip gates without silently selecting a bare name.
    return (
        Path(__file__).resolve().parent / "__missing_tools__" / (variable + "-set-path-to-" + name)
    )


CURL = discover_tool("curl")
OPENSSL = discover_tool("openssl")
