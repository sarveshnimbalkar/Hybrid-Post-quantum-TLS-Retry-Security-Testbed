"""Portable entrypoint; older Python can locate an installed 3.11+ runtime."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path


def candidates(root: Path) -> list[Path]:
    relative = "Scripts/python.exe" if os.name == "nt" else "bin/python"
    found = []
    if (root / ".venv-platform" / "platform-setup.json").is_file():
        found.append(root / ".venv-platform" / relative)
    found.append(root / ".venv-quality" / relative)
    for name in ("python3.14", "python3.13", "python3.12", "python3.11"):
        location = shutil.which(name)
        if location:
            found.append(Path(location))
    return found


def main() -> int:
    if sys.version_info >= (3, 11):  # noqa: UP036 - bootstrap also runs under older Python
        from tools.platform_checks.manage import main as managed_main

        return managed_main()
    root = Path(__file__).resolve().parent
    visited = {Path(sys.executable).resolve()}
    script = "import sys,ssl;sys.exit(0 if sys.version_info>=(3,11) and ssl.HAS_TLSv1_3 else 1)"
    for candidate in candidates(root):
        if not candidate.is_file() or candidate.resolve() in visited:
            continue
        visited.add(candidate.resolve())
        try:
            # Probe installed local interpreters only; never install packages/runtimes.
            result = subprocess.run(  # noqa: S603
                [str(candidate), "-I", "-c", script], capture_output=True, timeout=15, check=False
            )
        except (OSError, subprocess.SubprocessError):
            continue
        if result.returncode == 0:
            # Re-execute only this entrypoint with unchanged arguments, without a shell.
            return subprocess.run(  # noqa: S603
                [str(candidate), str(root / "platform_check.py"), *sys.argv[1:]],
                timeout=360,
                check=False,
            ).returncode
    print(
        "Python 3.11+ with TLS 1.3 is required. Invoke this file with an installed compatible Python.",
        file=sys.stderr,
    )
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
