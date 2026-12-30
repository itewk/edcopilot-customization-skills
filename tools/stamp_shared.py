"""Stamp the canonical ``shared/edcshared`` package into each skill.

``shared/edcshared/`` is the single canonical source. Every participating
speech-extension skill ships a byte-identical copy under
``skills/<skill>/scripts/edcshared/`` so the installed skill folder stays
self-contained with no install step. Run this script after any change under
``shared/edcshared/`` and commit the refreshed copies.

Usage::

    python tools/stamp_shared.py          # copy canonical -> every skill
    python tools/stamp_shared.py --check  # exit 1 if any copy drifts

All paths resolve relative to this script, never the current directory.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
CANONICAL = REPO_ROOT / "shared" / "edcshared"
PARTICIPANTS = (
    "edcopilot-canned-phrases",
    "edcopilot-copilot-events",
    "edcopilot-fleet-carrier-chatter",
    "edcopilot-space-station-chatter",
)


def _collect(root: Path) -> dict[str, bytes]:
    """Every tracked file under ``root`` keyed by its POSIX relative path."""
    if not root.is_dir():
        return {}
    files: dict[str, bytes] = {}
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        if "__pycache__" in path.parts or path.suffix == ".pyc":
            continue
        files[path.relative_to(root).as_posix()] = path.read_bytes()
    return files


def _stamped_root(skill: str) -> Path:
    return REPO_ROOT / "skills" / skill / "scripts" / "edcshared"


def _compare(canonical: dict[str, bytes], stamped: dict[str, bytes]) -> tuple[list[str], list[str], list[str]]:
    missing = sorted(set(canonical) - set(stamped))
    extra = sorted(set(stamped) - set(canonical))
    different = sorted(
        name for name in set(canonical) & set(stamped)
        if canonical[name] != stamped[name]
    )
    return missing, extra, different


def _check() -> int:
    canonical = _collect(CANONICAL)
    if not canonical:
        print(f"no canonical files found under {CANONICAL}", file=sys.stderr)
        return 1
    drifted = False
    for skill in PARTICIPANTS:
        target = _stamped_root(skill)
        stamped = _collect(target)
        missing, extra, different = _compare(canonical, stamped)
        if not target.is_dir() or missing or extra or different:
            drifted = True
            details = []
            if not target.is_dir():
                details.append("directory missing")
            if missing:
                details.append("missing: " + ", ".join(missing))
            if extra:
                details.append("extra: " + ", ".join(extra))
            if different:
                details.append("different: " + ", ".join(different))
            print(f"{skill}: DRIFT ({'; '.join(details)})")
        else:
            print(f"{skill}: ok ({len(stamped)} files)")
    return 1 if drifted else 0


def _stamp() -> int:
    canonical = _collect(CANONICAL)
    if not canonical:
        print(f"no canonical files found under {CANONICAL}", file=sys.stderr)
        return 1
    for skill in PARTICIPANTS:
        target = _stamped_root(skill)
        existing = _collect(target)
        removed = 0
        for name in sorted(set(existing) - set(canonical)):
            (target / name).unlink()
            removed += 1
        target.mkdir(parents=True, exist_ok=True)
        written = 0
        for name, data in canonical.items():
            destination = target / name
            if not destination.exists() or destination.read_bytes() != data:
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_bytes(data)
                written += 1
        print(f"{skill}: stamped {len(canonical)} files ({written} written, {removed} removed)")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Stamp shared/edcshared into the participating skills."
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="verify stamped copies match canonical; exit 1 on any drift",
    )
    args = parser.parse_args(argv)
    if args.check:
        return _check()
    return _stamp()


if __name__ == "__main__":
    raise SystemExit(main())
