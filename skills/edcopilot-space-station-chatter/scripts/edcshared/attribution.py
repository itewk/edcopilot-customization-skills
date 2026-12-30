"""Render and parse the two-line attribution pair for speech-extension blocks.

Every generated events block opens with two unclosed comment lines::

    <!-- Prompted-By: <commander>
    <!-- Authored-By: 🤖 OpenCode (<model>#<thinking_level>) using <skill>@<version>

The parser splits ``(<model>#<thinking_level>)`` at the last ``#`` so a model
id that itself carries a ``#`` still round-trips. A comment run with no
attribution line is ``"none"``; anything that carries an attribution line but
is not the exact two-line form naming the caller's skill is ``"invalid"``.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Sequence

PROMPTED_BY_PREFIX = "<!-- Prompted-By:"
AUTHORED_BY_PREFIX = "<!-- Authored-By:"

# The Authored-By body after its prefix: the tool, the parenthesised
# identity, and the "using <skill>@<version>" suffix.
_AUTHORED_BODY_RE = re.compile(
    r"🤖 OpenCode \((?P<identity>.+)\) "
    r"using (?P<skill>[^@\s]+)@(?P<version>\S+)"
)


@dataclass(frozen=True)
class Attribution:
    """The parsed provenance of one generated events block."""

    prompted_by: str
    model: str
    thinking_level: str
    skill: str
    version: str


def marker_field(value: str | None) -> str:
    """Normalise a provenance field for its attribution line.

    Each CR and LF becomes one space so a value can never split the comment
    line, the result is stripped, and a blank value reads ``unknown``.
    """
    if value is None:
        return "unknown"
    cleaned = str(value).replace("\r", " ").replace("\n", " ").strip()
    return cleaned or "unknown"


def render_attribution(
    prompted_by: str,
    model: str,
    thinking_level: str,
    version: str,
    *,
    skill: str,
) -> tuple[str, str]:
    """Render the two-line attribution pair, in order.

    Returns ``(prompted_line, authored_line)`` with the exact spelling the
    events format requires, naming ``skill`` in the Authored-By line.
    """
    prompted_line = f"{PROMPTED_BY_PREFIX} {marker_field(prompted_by)}"
    authored_line = (
        f"{AUTHORED_BY_PREFIX} 🤖 OpenCode "
        f"({marker_field(model)}#{marker_field(thinking_level)}) "
        f"using {skill}@{marker_field(version)}"
    )
    return prompted_line, authored_line


def parse_attribution(
    comment_run: Sequence[str],
    *,
    skill: str,
) -> tuple[str, Attribution | None]:
    """Parse a consecutive comment run directly above a tag line.

    Returns ``(state, attribution)`` where state is ``"none"`` (no
    attribution line in the run), ``"invalid"`` (an attribution line is
    present but the pair is malformed or names another skill), or ``"valid"``
    (the last two lines are an exact pair naming ``skill``).
    """
    lines = [line.strip() for line in comment_run]
    prompted_indices = [
        index
        for index, line in enumerate(lines)
        if line.startswith(PROMPTED_BY_PREFIX)
    ]
    authored_indices = [
        index
        for index, line in enumerate(lines)
        if line.startswith(AUTHORED_BY_PREFIX)
    ]
    if not prompted_indices and not authored_indices:
        return "none", None

    if len(lines) < 2:
        return "invalid", None

    prompted_line = lines[-2]
    authored_line = lines[-1]
    if not prompted_line.startswith(PROMPTED_BY_PREFIX):
        return "invalid", None
    if not authored_line.startswith(AUTHORED_BY_PREFIX):
        return "invalid", None
    if len(prompted_indices) != 1 or len(authored_indices) != 1:
        return "invalid", None

    prompted_by = prompted_line[len(PROMPTED_BY_PREFIX):].strip()
    body = authored_line[len(AUTHORED_BY_PREFIX):].strip()
    match = _AUTHORED_BODY_RE.fullmatch(body)
    if match is None:
        return "invalid", None

    identity = match.group("identity")
    if "#" not in identity:
        return "invalid", None
    model, _separator, thinking_level = identity.rpartition("#")
    if not model or not thinking_level:
        return "invalid", None

    parsed_skill = match.group("skill")
    if parsed_skill != skill:
        return "invalid", None

    version = match.group("version")
    return "valid", Attribution(
        prompted_by=prompted_by,
        model=model,
        thinking_level=thinking_level,
        skill=parsed_skill,
        version=version,
    )
