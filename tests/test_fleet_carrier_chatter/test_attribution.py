"""Hermetic tests for the fleet-carrier-events attribution pair helpers.

The two-line pair (``Prompted-By`` then ``Authored-By``) marks the provenance
of every fleet-carrier-events block. The parser side is pinned: it must split
the model/thinking identity at the last ``#`` so a model id carrying its own
hash still round-trips, and anything but the exact two-line form naming this
skill is ``invalid`` (while a plain non-attribution comment run is ``none``).
"""

from __future__ import annotations

from edcfc.common.attribution import (
    ATTRIBUTION_SKILL,
    AUTHORED_BY_PREFIX,
    PROMPTED_BY_PREFIX,
    Attribution,
    parse_attribution,
    render_attribution,
)


def test_render_attribution_pair_exact():
    prompted, authored = render_attribution(
        "CMDR Example",
        "opencode/deepseek-v4.1-flash",
        "high",
        "4.0.0",
    )

    assert prompted == "<!-- Prompted-By: CMDR Example"
    assert authored == (
        "<!-- Authored-By: 🤖 OpenCode "
        "(opencode/deepseek-v4.1-flash#high) "
        "using edcopilot-fleet-carrier-chatter@4.0.0"
    )
    assert PROMPTED_BY_PREFIX == "<!-- Prompted-By:"
    assert AUTHORED_BY_PREFIX == "<!-- Authored-By:"
    assert ATTRIBUTION_SKILL == "edcopilot-fleet-carrier-chatter"


def test_parse_attribution_round_trip():
    pair = list(
        render_attribution(
            "CMDR Example",
            "opencode/deepseek-v4.1-flash",
            "high",
            "4.0.0",
        )
    )

    state, attribution = parse_attribution(pair)

    assert state == "valid"
    assert attribution == Attribution(
        prompted_by="CMDR Example",
        model="opencode/deepseek-v4.1-flash",
        thinking_level="high",
        skill="edcopilot-fleet-carrier-chatter",
        version="4.0.0",
    )


def test_parse_attribution_model_containing_hash():
    pair = list(
        render_attribution(
            "CMDR Example",
            "opencode/flash#high",
            "high",
            "4.0.0",
        )
    )

    state, attribution = parse_attribution(pair)

    assert state == "valid"
    assert attribution is not None
    assert attribution.model == "opencode/flash#high"
    assert attribution.thinking_level == "high"


def test_parse_attribution_rejects_malformed_pair():
    prompted, authored = render_attribution(
        "CMDR Example",
        "opencode/flash",
        "high",
        "4.0.0",
    )

    # Only one line of the pair.
    assert parse_attribution([prompted]) == ("invalid", None)
    assert parse_attribution([authored]) == ("invalid", None)
    # Wrong order.
    assert parse_attribution([authored, prompted]) == ("invalid", None)
    # Missing the "using <skill>@<version>" suffix.
    unsuffixed = (
        "<!-- Authored-By: 🤖 OpenCode (opencode/flash#high)"
    )
    assert parse_attribution([prompted, unsuffixed]) == ("invalid", None)
    # A different skill.
    other_skill = (
        "<!-- Authored-By: 🤖 OpenCode (opencode/flash#high) "
        "using edcopilot-space-station-chatter@1.0.0"
    )
    assert parse_attribution([prompted, other_skill]) == ("invalid", None)
    # Non-attribution comments are none, not invalid.
    assert parse_attribution(["<!-- just a comment"]) == ("none", None)
    assert parse_attribution([]) == ("none", None)
