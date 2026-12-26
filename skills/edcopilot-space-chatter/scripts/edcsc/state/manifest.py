"""The manifest file: per-block theme, fingerprint and provenance state.

The manifest is one JSON document in ``context/space-chatter/``:

    {
      "version": 1,
      "blocks": [
        {
          "theme": "traffic-control",
          "fingerprint": "<sha256 hex>",
          "provenance": {
            "prompted_by": "CMDR Example",
            "model": "opencode/deepseek-v4.1-flash#high",
            "thinking_level": "high"
          }
        }
      ]
    }

``version`` is :data:`MANIFEST_VERSION`; ``blocks`` lists each conversation
block in file order with the theme that produced it, a sha256 fingerprint of
its rendered speaker lines (:func:`block_fingerprint`) and its provenance
(``prompted_by``, ``model``, ``thinking_level``; ``None`` for legacy entries
written before provenance moved into the manifest). The validator uses the
manifest to prove the generated file still matches what ``write`` emitted and
to count per-theme conversations; provenance is metadata, not part of the
fingerprint. Space Chatter content files carry no comments, so the manifest
is where attribution lives.

:func:`load_manifest` turns a missing file into None and a corrupt file into
a :class:`ManifestError` whose message names the path and the problem — a raw
``JSONDecodeError`` never escapes to the caller. Legacy block entries with no
``provenance`` key or ``null`` load with ``provenance=None``; a present
provenance must be an object with non-empty string ``prompted_by``, ``model``
and ``thinking_level``. :func:`save_manifest` writes atomically (temp file in
the same directory + ``os.replace``), UTF-8 without BOM, in ``version`` →
``blocks`` key order (entries in ``theme`` → ``fingerprint`` → ``provenance``
order), with LF line endings.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
from dataclasses import dataclass
from pathlib import Path

MANIFEST_VERSION = 1

# A sha256 hexdigest: exactly 64 hexadecimal characters.
_FINGERPRINT_RE = re.compile(r"^[0-9a-fA-F]{64}$")


class ManifestError(Exception):
    """Corrupt or unreadable manifest state, diagnosed with the path at hand."""


# The provenance fields in canonical order.
_PROVENANCE_FIELDS = ("prompted_by", "model", "thinking_level")


@dataclass
class ManifestBlock:
    """One conversation block's theme, content fingerprint and provenance."""

    theme: str
    fingerprint: str
    provenance: dict | None = None


@dataclass
class Manifest:
    """The manifest document as Python values."""

    blocks: list[ManifestBlock]
    version: int = MANIFEST_VERSION

    def to_dict(self) -> dict:
        """The manifest's JSON object, keys in ``version`` → ``blocks`` order.

        Each block entry follows ``theme`` → ``fingerprint`` → ``provenance``;
        a provenance dict follows ``prompted_by`` → ``model`` →
        ``thinking_level``, and ``None`` serialises as JSON ``null``.
        """
        blocks: list[dict] = []
        for block in self.blocks:
            provenance: dict | None = None
            if block.provenance is not None:
                provenance = {
                    field: block.provenance.get(field)
                    for field in _PROVENANCE_FIELDS
                }
            blocks.append(
                {
                    "theme": block.theme,
                    "fingerprint": block.fingerprint,
                    "provenance": provenance,
                }
            )
        return {"version": self.version, "blocks": blocks}


def block_fingerprint(lines: list[str]) -> str:
    """sha256 hexdigest of the UTF-8 speaker lines stripped and joined by LF."""
    payload = "\n".join(line.strip() for line in lines)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _is_int(value: object) -> bool:
    """True for a real integer value; booleans are not integers here."""
    return isinstance(value, int) and not isinstance(value, bool)


def _load_blocks(path: Path, value: object) -> list[ManifestBlock]:
    """Validate the ``blocks`` list; every problem is a :class:`ManifestError`."""
    if not isinstance(value, list):
        raise ManifestError(
            f"corrupt manifest file {path}: blocks must be a list of objects, "
            f"got {value!r}"
        )
    blocks: list[ManifestBlock] = []
    for index, entry in enumerate(value):
        where = f"blocks[{index}]"
        if not isinstance(entry, dict):
            raise ManifestError(
                f"corrupt manifest file {path}: {where} must be an object with "
                f"theme and fingerprint, got {entry!r}"
            )
        theme = entry.get("theme")
        if not isinstance(theme, str) or not theme.strip():
            raise ManifestError(
                f"corrupt manifest file {path}: {where} theme must be a "
                f"non-empty string, got {theme!r}"
            )
        fingerprint = entry.get("fingerprint")
        if not isinstance(fingerprint, str) or not _FINGERPRINT_RE.fullmatch(
            fingerprint
        ):
            raise ManifestError(
                f"corrupt manifest file {path}: {where} fingerprint must be 64 "
                f"hex characters, got {fingerprint!r}"
            )
        provenance = _load_provenance(path, where, entry.get("provenance"))
        blocks.append(
            ManifestBlock(
                theme=theme, fingerprint=fingerprint, provenance=provenance
            )
        )
    return blocks


def _load_provenance(path: Path, where: str, value: object) -> dict | None:
    """Validate one block entry's ``provenance`` value.

    Absent and ``null`` are the legacy state and load as ``None``. A present
    provenance must be an object whose ``prompted_by``, ``model`` and
    ``thinking_level`` are non-empty strings; unknown keys are ignored.
    """
    if value is None:
        return None
    if not isinstance(value, dict):
        raise ManifestError(
            f"corrupt manifest file {path}: {where} provenance must be an "
            f"object with non-empty string prompted_by, model and "
            f"thinking_level, got {value!r}"
        )
    provenance: dict[str, str] = {}
    for field in _PROVENANCE_FIELDS:
        field_value = value.get(field)
        if not isinstance(field_value, str) or not field_value.strip():
            raise ManifestError(
                f"corrupt manifest file {path}: {where} provenance.{field} "
                f"must be a non-empty string, got {field_value!r}"
            )
        provenance[field] = field_value
    return provenance


def load_manifest(path: Path) -> Manifest | None:
    """The manifest at ``path``: None when missing, :class:`ManifestError` when corrupt.

    A missing file is the normal first-run state, so it yields None (live
    validation degrades to a warning, generated validation to an error).
    Anything unreadable or structurally wrong raises :class:`ManifestError`
    naming the path and the problem. Legacy block entries without a
    ``provenance`` key (or with ``null``) load with ``provenance=None``; a
    present provenance must be an object with non-empty string
    ``prompted_by``, ``model`` and ``thinking_level``. Unknown keys at the top
    level, inside block entries and inside provenance objects are ignored for
    forward compatibility; a save drops them. The read is ``utf-8-sig`` so a
    BOM'd file still loads.
    """
    try:
        raw = path.read_text(encoding="utf-8-sig")
    except FileNotFoundError:
        return None
    except (OSError, UnicodeDecodeError) as exc:
        raise ManifestError(f"cannot read manifest file {path}: {exc}") from exc

    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ManifestError(f"corrupt manifest file {path}: {exc}") from exc

    if not isinstance(data, dict):
        raise ManifestError(
            f"corrupt manifest file {path}: top level must be a JSON object"
        )

    version = data.get("version")
    if not _is_int(version) or version != MANIFEST_VERSION:
        raise ManifestError(
            f"corrupt manifest file {path}: unsupported manifest version "
            f"{version!r} (expected {MANIFEST_VERSION})"
        )

    blocks = _load_blocks(path, data.get("blocks"))
    return Manifest(blocks=blocks, version=version)


def save_manifest(path: Path, manifest: Manifest) -> None:
    """Write ``manifest`` to ``path`` atomically, keys in ``version`` → ``blocks`` order.

    The document goes to a temp file in the same directory first, then
    ``os.replace`` moves it into place, so a reader never sees a half-written
    file and a failed save leaves the previous one intact. The encoding is
    UTF-8 without BOM and the line endings are LF on every platform.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temp_name = tempfile.mkstemp(
        dir=path.parent, prefix=f".{path.name}.", suffix=".tmp"
    )
    temporary = Path(temp_name)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as handle:
            json.dump(manifest.to_dict(), handle, indent=2, ensure_ascii=False)
            handle.write("\n")
        os.replace(temporary, path)
    except BaseException:
        try:
            temporary.unlink(missing_ok=True)
        except OSError:
            pass
        raise
