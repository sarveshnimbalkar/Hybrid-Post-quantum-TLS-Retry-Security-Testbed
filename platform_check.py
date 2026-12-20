"""Portable entrypoint for setup and normal socket/TLS checks only."""

import sys

if sys.version_info < (3, 11):  # noqa: UP036 - reject older bootstrap interpreters clearly
    raise SystemExit("Python 3.11 or newer is required")

from tools.platform_checks.manage import main

if __name__ == "__main__":
    raise SystemExit(main())
