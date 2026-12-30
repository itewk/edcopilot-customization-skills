"""Shared CLI plumbing for the EDCoPilot speech-extension skills.

Everything here is stdlib only: four skills carried byte-identical copies of
these helpers in their ``cli.py`` modules. Skill modules keep their own
``build_parser``, command handlers and message prefixes; they delegate the
generic output lines, scalar parsers, payload reading and ``main`` dispatch
to this module.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

# A bare integer literal (optional leading minus; range checks decide whether
# a negative value is a refusal rather than a usage error).
_INT_RE = re.compile(r"-?\d+\Z")


def command_version(args, version: str) -> int:
    """Print the release version and nothing else."""
    print(version)
    return 0


def report_line(
    label: str, ok: bool, detail: str, hint: str | None = None
) -> bool:
    """Print one ``OK``/``FAIL`` doctor line; FAIL adds a ``fix:`` hint."""
    print(f"{'OK  ' if ok else 'FAIL'} {label}: {detail}")
    if not ok and hint:
        print(f"     fix: {hint}")
    return ok


def warn_line(label: str, detail: str) -> None:
    """Print a bare ``WARN`` doctor line (never moves the exit code)."""
    print(f"WARN {label}: {detail}")


def diagnose(error: str, fix: str) -> int:
    """Report an error/fix refusal pair on stderr and return exit 1."""
    print(f"error: {error}", file=sys.stderr)
    print(f"fix: {fix}", file=sys.stderr)
    return 1


def usage_error(prefix: str, message: str) -> int:
    """Report a usage error: prefixed message on stderr, exit 2."""
    print(f"{prefix}{message}", file=sys.stderr)
    return 2


def parse_bool(text: str) -> bool | None:
    """``true``/``false`` case-insensitively only; anything else is None."""
    lowered = text.strip().lower()
    if lowered == "true":
        return True
    if lowered == "false":
        return False
    return None


def parse_int(text: str) -> int | None:
    """A bare integer literal, or None when ``text`` is not one."""
    if not _INT_RE.match(text):
        return None
    return int(text)


def normalize_percent(value: float) -> int | float:
    """Store integral percentages as ints so JSON shows ``60``, not ``60.0``."""
    if float(value).is_integer():
        return int(value)
    return float(value)


def format_percent(value: int | float) -> str:
    """Display a percent value compactly (``60`` for 60.0)."""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


def read_payload(source: str) -> str | None:
    """The payload text from ``source``: a file path, or ``-`` for stdin.

    Returns None after printing an ``error:``/``fix:`` refusal when the
    source cannot be read or decoded, so the caller exits 1 without a
    traceback. ``sys.stdin`` is resolved through the ``sys`` module at call
    time so tests can monkeypatch it.
    """
    try:
        if source == "-":
            return sys.stdin.read()
        return Path(source).read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as exc:
        print(f"error: cannot read the payload: {exc}", file=sys.stderr)
        print(
            f"fix: check that {source!r} exists and is readable "
            "(or pass - to read the payload from stdin)",
            file=sys.stderr,
        )
        return None


def run_main(build_parser, argv=None) -> int:
    """Parse ``argv`` with ``build_parser()`` and dispatch the subcommand."""
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command is None:
        parser.print_help()
        return 0

    return args.func(args)
