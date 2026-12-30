"""Hermetic tests for the copilot-events attribution pair helpers.

The two-line pair (``Prompted-By`` then ``Authored-By``) marks the provenance
of every copilot-events block. The parser must split the model/thinking
identity at the last ``#`` so a model id carrying its own hash still
round-trips, and anything but the exact two-line form naming this skill is
``invalid`` (while a plain non-attribution comment run is ``none``).
"""

from __future__ import annotations

from edcpe.common.attribution import (
    ATTRIBUTION_SKILL,
    AUTHORED_BY_PREFIX,
    PROMPTED_BY_PREFIX,
    Attribution,
    parse_attribution,
    render_attribution,
)


def test_render_attribution_pair_exact():
    prompted, authored = render_attribution(
        "CMDR Test",
        "provider/model",
        "high",
        "3.2.0",
    )

    assert prompted == "<!-- Prompted-By: CMDR Test"
    assert authored == (
        "<!-- Authored-By: 🤖 OpenCode "
        "(provider/model#high) "
        "using edcopilot-copilot-events@3.2.0"
    )
    assert PROMPTED_BY_PREFIX == "<!-- Prompted-By:"
    assert AUTHORED_BY_PREFIX == "<!-- Authored-By:"
    assert ATTRIBUTION_SKILL == "edcopilot-copilot-events"


def test_parse_attribution_round_trip():
    pair = list(
        render_attribution(
            "CMDR Test",
            "provider/model",
            "high",
            "3.2.0",
        )
    )

    state, attribution = parse_attribution(pair)

    assert state == "valid"
    assert attribution == Attribution(
        prompted_by="CMDR Test",
        model="provider/model",
        thinking_level="high",
        skill="edcopilot-copilot-events",
        version="3.2.0",
    )


def test_parse_attribution_model_containing_hash():
    pair = list(
        render_attribution(
            "CMDR Test",
            "provider/flash#high",
            "low",
            "3.2.0",
        )
    )

    state, attribution = parse_attribution(pair)

    assert state == "valid"
    assert attribution is not None
    assert attribution.model == "provider/flash#high"
    assert attribution.thinking_level == "low"


def test_parse_attribution_none_and_invalid():
    assert parse_attribution([]) == ("none", None)
    assert parse_attribution(["<!-- just a comment"]) == ("none", None)

    prompted, authored = render_attribution(
        "CMDR Test", "provider/model", "high", "3.2.0"
    )

    # Single line.
    assert parse_attribution([prompted]) == ("invalid", None)
    assert parse_attribution([authored]) == ("invalid", None)
    # Wrong order.
    assert parse_attribution([authored, prompted]) == ("invalid", None)
    # Wrong skill.
    wrong_skill = authored.replace(
        "edcopilot-copilot-events", "edcopilot-fleet-carrier-chatter"
    )
    assert parse_attribution([prompted, wrong_skill]) == ("invalid", None)
    # Bad identity: no # separator.
    bad_identity = (
        "<!-- Authored-By: 🤖 OpenCode (provider/model) "
        "using edcopilot-copilot-events@3.2.0"
    )
    assert parse_attribution([prompted, bad_identity]) == ("invalid", None)
    # Bad identity: missing thinking level after #.
    empty_level = (
        "<!-- Authored-By: 🤖 OpenCode (provider/model#) "
        "using edcopilot-copilot-events@3.2.0"
    )
    assert parse_attribution([prompted, empty_level]) == ("invalid", None)
    # Missing Prompted-By (two authored lines? no, only authored with an
    # extra unrelated comment before it).
    extra = ["<!-- unrelated", authored]
    assert parse_attribution(extra) == ("invalid", None)
