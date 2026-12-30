"""Shared file-io helpers for the speech-extension writers.

This package is stdlib-only Python: no third-party packages, no network. The
helpers cover the mechanics the writers share: normalising provenance fields
for attribution comments and manifests, reading an existing text file with
BOM tolerance, detecting the dominant newline style, writing bytes atomically
through a temp sibling and ``os.replace``, deriving the UTC backup timestamp,
copying previous live bytes to a timestamped backup file, and refreshing the
generated ``README.md`` from a skill-shipped template.
"""

from __future__ import annotations

import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path

# The UTF-8 BOM: output never writes one, and reads tolerate an input one.
BOM = b"\xef\xbb\xbf"


def provenance_field(value) -> str:
    """Normalize one provenance value: CR/LF -> space, strip, blank -> unknown.

    Every character of the value survives (emoji and other non-ASCII
    included) except that each CR and each LF becomes a single space; the
    result is stripped and a blank value reads ``unknown``.
    """
    if value is None:
        return "unknown"
    cleaned = str(value).replace("\r", " ").replace("\n", " ").strip()
    return cleaned or "unknown"


def normalize_provenance(
    value: dict | None, default_prompted_by: str | None
) -> dict:
    """Resolve and normalize one block's provenance for rendering.

    ``prompted_by`` comes from the effective provenance, falling back to
    ``default_prompted_by`` and then ``unknown``. Every field is normalized
    with :func:`provenance_field`; the result has the canonical
    ``prompted_by`` -> ``model`` -> ``thinking_level`` key order.
    """
    source = value if isinstance(value, dict) else {}
    prompted_by = source.get("prompted_by")
    if prompted_by is None:
        prompted_by = default_prompted_by
    return {
        "prompted_by": provenance_field(prompted_by),
        "model": provenance_field(source.get("model")),
        "thinking_level": provenance_field(source.get("thinking_level")),
    }


def existing_file_text(path: Path) -> str | None:
    """The existing file's text (BOM tolerated), or None when absent."""
    try:
        raw = path.read_bytes()
    except FileNotFoundError:
        return None
    return raw.decode("utf-8-sig")


def dominant_newline(text: str | None) -> str:
    """CRLF when at least as common as LF, else LF; a new file uses os.linesep.

    A text with no newline at all (or None) takes the platform separator.
    """
    if text is None:
        return os.linesep
    crlf = text.count("\r\n")
    lf = text.count("\n") - crlf
    if crlf == 0 and lf == 0:
        return os.linesep
    return "\r\n" if crlf >= lf else "\n"


def atomic_write_bytes(path: Path, data: bytes) -> None:
    """Write ``data`` to ``path`` atomically via a temp sibling and os.replace."""
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temp_name = tempfile.mkstemp(
        dir=path.parent, prefix=f".{path.name}.", suffix=".tmp"
    )
    temporary = Path(temp_name)
    try:
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(data)
        os.replace(temporary, path)
    except BaseException:
        try:
            temporary.unlink(missing_ok=True)
        except OSError:
            pass
        raise


def utc_stamp() -> str:
    """The backup timestamp: UTC ``YYYYMMDDTHHMMSS`` (sortable, ASCII)."""
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")


def backup_bytes(
    raw: bytes, backup_dir: Path, *, base_name: str, stamp: str
) -> Path:
    """Write previous live bytes into ``backup_dir`` under a stamped name.

    The name is ``<base_name>.<stamp>.txt``; a name collision (for example
    within the same second when the stamp is fixed) takes a ``-1``, ``-2``
    ... suffix rather than overwriting an earlier backup. ``backup_dir`` is
    the final destination directory; the caller's wrapper adds any skill
    subdirectory where needed.
    """
    backup_dir.mkdir(parents=True, exist_ok=True)
    path = backup_dir / f"{base_name}.{stamp}.txt"
    counter = 1
    while path.exists():
        path = backup_dir / f"{base_name}.{stamp}-{counter}.txt"
        counter += 1
    path.write_bytes(raw)
    return path


def refresh_readme(
    readme_path: Path, template_path: Path, *, atomic: bool = False
) -> None:
    """Copy ``template_path`` bytes to ``readme_path``, creating parents.

    With ``atomic=True`` the copy goes through :func:`atomic_write_bytes`
    (temp sibling plus ``os.replace``); otherwise the parent directory is
    created and the bytes are written directly.
    """
    data = template_path.read_bytes()
    if atomic:
        atomic_write_bytes(readme_path, data)
    else:
        readme_path.parent.mkdir(parents=True, exist_ok=True)
        readme_path.write_bytes(data)
