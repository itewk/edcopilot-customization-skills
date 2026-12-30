"""Render and parse the fleet-carrier-events two-line attribution pair.

Thin adapter over :mod:`edcshared.attribution` binding this skill's name.
Every generated fleet-carrier-events block opens with two unclosed comment
lines::

    <!-- Prompted-By: <commander>
    <!-- Authored-By: 🤖 OpenCode (<model>#<thinking_level>) using edcopilot-fleet-carrier-chatter@<version>

The parser splits ``(<model>#<thinking_level>)`` at the last ``#`` so a model
id that itself carries a ``#`` still round-trips. A comment run with no
attribution line is ``"none"``; anything that carries an attribution line but
is not the exact two-line form naming this skill is ``"invalid"``.
"""

from __future__ import annotations

from typing import Sequence

from edcshared.attribution import (
    AUTHORED_BY_PREFIX,
    PROMPTED_BY_PREFIX,
    Attribution,
    marker_field as _marker_field,
)
from edcshared.attribution import parse_attribution as _parse_attribution
from edcshared.attribution import render_attribution as _render_attribution

ATTRIBUTION_SKILL = "edcopilot-fleet-carrier-chatter"


def render_attribution(
    prompted_by: str,
    model: str,
    thinking_level: str,
    version: str,
) -> tuple[str, str]:
    """Render the two-line attribution pair, in order."""
    return _render_attribution(
        prompted_by,
        model,
        thinking_level,
        version,
        skill=ATTRIBUTION_SKILL,
    )


def parse_attribution(
    comment_run: Sequence[str],
) -> tuple[str, Attribution | None]:
    """Parse a consecutive comment run directly above a tag line."""
    return _parse_attribution(comment_run, skill=ATTRIBUTION_SKILL)
