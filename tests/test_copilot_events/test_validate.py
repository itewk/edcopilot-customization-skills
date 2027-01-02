"""Hermetic tests for copilot-events master observation and validation.

:func:`edcpe.validate.checks.validate_events_content` is pure over the file
text and the rules: every test builds its file with the real attribution
renderer and checks finding levels, codes and message fragments. The master
observation is read-only against a ``tmp_path`` fixture. No network, no real
EDCoPilot folders.
"""

from __future__ import annotations

from edcpe.common.attribution import render_attribution
from edcpe.state.rules import (
    FilterQuota,
    TargetOverride,
    Theme,
    default_rules,
)
from edcpe.state.tags import KNOWN_FILTERS
from edcpe.validate.checks import (
    CANON_META_TERMS,
    Finding,
    allowed_event_tokens,
    leading_filter_names,
    master_event_observations,
    validate_events_content,
)

PROMPTED_BY = "CMDR Example"
MODEL = "provider/model"
THINKING = "high"
VERSION = "4.0.1"


def rules_for(
    *targets,
    filters=(),
    banned_words=(),
    canon_as_reality=True,
    replace_shipped=False,
    personality=("Friendly and concise.",),
    themes=None,
):
    """Valid rules with target_total 0, tag overrides and one default theme."""
    rules = default_rules()
    rules.personality = list(personality)
    rules.themes = (
        list(themes)
        if themes is not None
        else [
            Theme(
                name="Standard",
                description="General chatter",
                lore="",
                count=1,
            )
        ]
    )
    rules.filters = list(filters)
    rules.target_total = 0
    rules.target_overrides = [
        TargetOverride(pattern=tag, count=count) for tag, count in targets
    ]
    rules.banned_words = list(banned_words)
    rules.canon_as_reality = canon_as_reality
    rules.replace_shipped = replace_shipped
    return rules


def family_text(
    tag,
    lines,
    *,
    replace=False,
    attributed=True,
    prompted_by=PROMPTED_BY,
):
    """Build one family block: attribution pair + @tag + optional REPLACE."""
    parts: list[str] = []
    if attributed:
        parts.extend(
            render_attribution(prompted_by, MODEL, THINKING, VERSION)
        )
    parts.append(f"@{tag}")
    if replace:
        parts.append("REPLACE")
    parts.extend(lines)
    return "\n".join(parts) + "\n"


def validate(text, rules, *, master_present=True, **kwargs):
    return validate_events_content(
        text,
        rules,
        master_present=master_present,
        **kwargs,
    )


def codes(findings):
    return [finding.code for finding in findings]


def by_code(findings, code):
    return [finding for finding in findings if finding.code == code]


# ---------------------------------------------------------------------------
# Master observation and allowed tokens
# ---------------------------------------------------------------------------


def test_master_event_observations_filters_and_unions(tmp_path):
    master = tmp_path / "master.txt"
    source = (
        "<!-- comment <CommentToken> <LAUGH>\n"
        "@MiningCoreDetected\n"
        "<!-- inside comment <InsideCommentToken>\n"
        "<$coreMaterial> <LAUGH> <SIGH> <STYLE:amused> <none>\n"
        "UPDATEDB\n"
        "REPLACE\n"
        "img_url=http://example/<imgurlToken>\n"
        "@NotOwnedTag\n"
        "<NotOwnedToken>\n"
        "\n"
        "<AfterBlankToken>\n"
        "@MiningCoreDetected REPLACE\n"
        "<$extraCore> <BREATH> <CLEARTHROAT>\n"
        "@DisplayingHotspotSearchResults\n"
        "<$parmSignalType> <COUGH> <YAWN> <none2>\n"
        "@MiningProspectorReport <!-- trailing comment\n"
        "<$contentlevel> <materialPercentages>\n"
        "@JoinedTelepresenceSession\n"
        "<$hostCommander>\n"
        "@CustomScanDetected2\n"
        "<pirateName>\n"
        "@RemainingNeutronWaypointsAndJumpsInRoute\n"
        "<$waypointsRemaining> <$jumpsremaining>\n"
        "@CustomWarning1\n"
        "<CustomWarning1> <CustomWarning2> <CustomStronghold>\n"
        "@CustomWarning2\n"
        "@CustomStronghold\n"
        "<CustomStronghold> <ExtraUnderHelper>\n"
    )
    # Exercise utf-8-sig and CRLF normalisation at the same time.
    data = b"\xef\xbb\xbf" + source.replace("\n", "\r\n").encode("utf-8")
    master.write_bytes(data)

    tokens, present = master_event_observations(master)

    assert present is True
    assert tokens["MiningCoreDetected"] == {"$coreMaterial", "$extraCore"}
    assert tokens["DisplayingHotspotSearchResults"] == {"$parmSignalType"}
    assert tokens["MiningProspectorReport"] == {
        "$contentlevel",
        "materialPercentages",
    }
    assert tokens["JoinedTelepresenceSession"] == {"$hostCommander"}
    assert tokens["CustomScanDetected2"] == {"pirateName"}
    assert tokens["RemainingNeutronWaypointsAndJumpsInRoute"] == {
        "$waypointsRemaining",
        "$jumpsremaining",
    }
    assert tokens.get("CustomWarning1", set()) == set()
    assert tokens["CustomStronghold"] == {"ExtraUnderHelper"}

    excluded = (
        "LAUGH",
        "SIGH",
        "BREATH",
        "CLEARTHROAT",
        "COUGH",
        "YAWN",
        "STYLE:amused",
        "none",
        "none2",
        "CommentToken",
        "InsideCommentToken",
        "NotOwnedToken",
        "AfterBlankToken",
        "imgurlToken",
        "CustomWarning1",
        "CustomWarning2",
        "CustomStronghold",
    )
    observed = {
        token.lower()
        for tag_tokens in tokens.values()
        for token in tag_tokens
    }
    for token in excluded:
        assert token.lower() not in observed, token
    assert "NotOwnedTag" not in tokens


def test_master_event_observations_missing_file(tmp_path):
    assert master_event_observations(tmp_path / "missing.txt") == ({}, False)


def test_allowed_event_tokens_union_is_lowercased():
    allowed = allowed_event_tokens("MiningCoreDetected")
    assert "$corematerial" in allowed
    assert "corematerial" in allowed
    assert "commander" in allowed

    extended = allowed_event_tokens(
        "MiningCoreDetected", {"MiningCoreDetected": {"NewToken"}}
    )
    assert "newtoken" in extended


def test_leading_filter_names_canonicalises_in_order_without_dedupe():
    assert leading_filter_names(
        "(allbusiness)(profanity)Hello <Commander>."
    ) == ["allbusiness", "profanity"]
    assert leading_filter_names(
        "(PROFANITY)(innuendo)(smoke)Hi"
    ) == ["profanity", "innuendo", "smoke"]
    assert leading_filter_names("(cmdrismale)Hi") == ["CMDRisMale"]
    assert leading_filter_names("Hello (profanity) there") == []
    assert leading_filter_names("(profanity)(profanity)Hi") == [
        "profanity",
        "profanity",
    ]


# ---------------------------------------------------------------------------
# Clean file, master missing and rules findings
# ---------------------------------------------------------------------------


def test_clean_family_passes_with_master_present():
    tag = "MiningCoreDetected"
    text = family_text(
        tag, ("<Commander>, core detected: <$coreMaterial>.",)
    )
    assert validate(text, rules_for((tag, 1))) == []


def test_missing_master_warns_once_and_degrades_token_unknown():
    tag = "MiningCoreDetected"
    clean = family_text(
        tag, ("<Commander>, core detected: <$coreMaterial>.",)
    )
    findings = validate(clean, rules_for((tag, 1)), master_present=False)
    assert [finding.code for finding in findings] == ["master_missing"]
    assert isinstance(findings[0], Finding)
    assert findings[0].level == "warning"
    assert not any(finding.level == "error" for finding in findings)

    unknown_text = family_text(tag, ("<Commander>, use <Bogus>.",))
    findings = validate(
        unknown_text, rules_for((tag, 1)), master_present=False
    )
    assert [finding.code for finding in findings] == [
        "master_missing",
        "token_unknown",
    ]
    assert findings[0].level == "warning"
    assert findings[1].level == "warning"
    assert not any(finding.level == "error" for finding in findings)

    findings = validate(
        unknown_text, rules_for((tag, 1)), master_present=True
    )
    assert [finding.code for finding in findings] == ["token_unknown"]
    assert findings[0].level == "error"


def test_rules_problems_reported_as_rules_errors():
    tag = "MiningCoreDetected"
    text = family_text(tag, ("<Commander>, core detected.",))
    findings = validate(text, rules_for((tag, 1), personality=()))
    rules_findings = by_code(findings, "rules")
    assert len(rules_findings) == 1
    assert rules_findings[0].level == "error"
    assert "personality" in rules_findings[0].message


def test_canon_meta_terms_are_the_14_pinned_terms():
    assert len(CANON_META_TERMS) == 14
    assert "Elite Dangerous" in CANON_META_TERMS
    assert "NPCs" in CANON_META_TERMS


# ---------------------------------------------------------------------------
# Parser findings through validate
# ---------------------------------------------------------------------------


def test_parser_findings_surface_through_validate():
    tag = "MiningCoreDetected"

    findings = validate("@NotATag\ncontent\n", rules_for())
    assert codes(findings) == ["tag_unknown"]

    findings = validate("stray line\n", rules_for())
    assert codes(findings) == ["outside_block"]

    duplicate = (
        family_text(tag, ("Core one.",))
        + "\n"
        + family_text(tag, ("Core two.",))
    )
    findings = validate(duplicate, rules_for((tag, 1)))
    assert codes(findings) == ["tag_duplicate"]

    findings = validate(f"@{tag}\nCore one.\n", rules_for((tag, 1)))
    assert codes(findings) == ["attribution_missing"]

    invalid = (
        "<!-- Prompted-By: Other\n"
        "<!-- Authored-By: 🤖 OpenCode (model#high) using "
        "other-skill@4.0.1\n"
        f"@{tag}\n"
        "Core one.\n"
    )
    findings = validate(invalid, rules_for((tag, 1)))
    assert codes(findings) == ["attribution_invalid"]


# ---------------------------------------------------------------------------
# REPLACE, file markers, probability and voice shape
# ---------------------------------------------------------------------------


def test_updatedb_example_and_voice_shape():
    tag = "MiningCoreDetected"

    findings = validate(family_text(tag, ("UPDATEDB",)), rules_for((tag, 1)))
    assert codes(findings) == ["updatedb_forbidden"]

    for wrapper in ("[example]", "[\\example]", "[EXAMPLE]"):
        findings = validate(
            family_text(tag, (wrapper,)), rules_for((tag, 1))
        )
        assert codes(findings) == ["example_wrapper"], wrapper

    findings = validate(
        family_text(tag, ("[<fcCaptain>] Hi <Commander>.",)),
        rules_for((tag, 1)),
    )
    assert codes(findings) == ["voice_shape"]
    assert findings[0].level == "error"
    assert "line 4" in findings[0].message


def test_probability_forbidden():
    tag = "MiningCoreDetected"
    text = family_text(
        tag, ("{5}Hi <Commander>.", "{x}Hi <Commander>.")
    )
    findings = validate(text, rules_for((tag, 2)))
    assert codes(findings) == [
        "probability_forbidden",
        "probability_forbidden",
    ]
    assert all(finding.level == "error" for finding in findings)
    assert "line 4" in findings[0].message
    assert "line 5" in findings[1].message
    assert "@" + tag in findings[0].message


def test_probability_forbidden_after_leading_filter_chain():
    tag = "MiningCoreDetected"
    rules = rules_for(
        (tag, 1), filters=(FilterQuota(name="profanity", count=1),)
    )
    text = family_text(tag, ("(profanity){50}Hi <Commander>.",))
    findings = validate(text, rules)
    assert codes(findings) == ["probability_forbidden"]
    assert findings[0].level == "error"
    assert "line 4" in findings[0].message


def test_replace_codes():
    tag = "MiningCoreDetected"
    clean = "<Commander>, core detected."

    findings = validate(
        family_text(tag, (clean,), replace=True),
        rules_for((tag, 1), replace_shipped=False),
    )
    assert codes(findings) == ["replace_unexpected"]
    assert "line 4" in findings[0].message

    assert (
        validate(
            family_text(tag, (clean,), replace=True),
            rules_for((tag, 1), replace_shipped=True),
        )
        == []
    )

    findings = validate(
        family_text(tag, (clean,)),
        rules_for((tag, 1), replace_shipped=True),
    )
    assert codes(findings) == ["replace_missing"]
    assert "line 3" in findings[0].message

    findings = validate(
        family_text(tag, (clean, "REPLACE")),
        rules_for((tag, 1), replace_shipped=True),
    )
    assert codes(findings) == ["replace_position"]
    assert "line 5" in findings[0].message


# ---------------------------------------------------------------------------
# Filters
# ---------------------------------------------------------------------------


def test_filter_unknown_unplanned_and_position():
    tag = "MiningCoreDetected"

    findings = validate(
        family_text(tag, ("(smoke)Hello <Commander>.",)),
        rules_for((tag, 1)),
    )
    assert codes(findings) == ["filter_unknown"]
    assert "smoke" in findings[0].message
    assert "line 4" in findings[0].message

    findings = validate(
        family_text(tag, ("(profanity)Hello <Commander>.",)),
        rules_for((tag, 1)),
    )
    assert codes(findings) == ["filter_unplanned"]
    assert "profanity" in findings[0].message

    findings = validate(
        family_text(tag, ("Hello <Commander> (profanity) there.",)),
        rules_for((tag, 1)),
    )
    assert codes(findings) == ["filter_position"]
    assert "line 4" in findings[0].message


def test_filter_count_counts_each_filter_per_line():
    tag = "MiningCoreDetected"
    filters = (
        FilterQuota(name="profanity", count=2),
        FilterQuota(name="innuendo", count=1),
    )
    rules = rules_for((tag, 2), filters=filters)

    # One line carries both filters, another carries profanity only: both
    # planned counts match.
    text = family_text(
        tag,
        (
            "(profanity)(innuendo)Hello <Commander>.",
            "(profanity)World <Commander>.",
        ),
    )
    assert validate(text, rules) == []

    # Only one line carries profanity against a plan of 2.
    text = family_text(
        tag,
        (
            "(profanity)(innuendo)Hello <Commander>.",
            "World <Commander>.",
        ),
    )
    findings = validate(text, rules)
    assert codes(findings) == ["filter_count"]
    assert findings[0].level == "error"
    assert (
        findings[0].message
        == "filter (profanity): 1 line(s), planned 2"
    )

    # Innuendo absent entirely counts 0.
    text = family_text(
        tag,
        (
            "(profanity)Hello <Commander>.",
            "(profanity)World <Commander>.",
        ),
    )
    findings = validate(text, rules)
    assert codes(findings) == ["filter_count"]
    assert (
        findings[0].message
        == "filter (innuendo): 0 line(s), planned 1"
    )


def test_all_known_filters_accepted_in_leading_chain():
    tag = "MiningCoreDetected"
    for name in sorted(KNOWN_FILTERS):
        rules = rules_for(
            (tag, 1), filters=(FilterQuota(name=name, count=1),)
        )
        text = family_text(tag, (f"({name})Hello <Commander>.",))
        findings = validate(text, rules)
        assert findings == [], (name, findings)


def test_multiple_filters_and_allbusiness_notranslate_allowed():
    tag = "MiningCoreDetected"

    rules = rules_for(
        (tag, 2),
        filters=(
            FilterQuota(name="profanity", count=2),
            FilterQuota(name="innuendo", count=2),
        ),
    )
    text = family_text(
        tag,
        (
            "(profanity)(innuendo)One <Commander>.",
            "(profanity)(innuendo)Two <Commander>.",
        ),
    )
    assert validate(text, rules) == []

    rules = rules_for(
        (tag, 1), filters=(FilterQuota(name="allbusiness", count=1),)
    )
    assert (
        validate(
            family_text(tag, ("(allbusiness)Hello <Commander>.",)), rules
        )
        == []
    )

    rules = rules_for(
        (tag, 1), filters=(FilterQuota(name="notranslate", count=1),)
    )
    assert (
        validate(
            family_text(tag, ("(notranslate)Hello <Commander>.",)), rules
        )
        == []
    )

    rules = rules_for(
        (tag, 1),
        filters=(
            FilterQuota(name="allbusiness", count=1),
            FilterQuota(name="profanity", count=1),
        ),
    )
    text = family_text(
        tag, ("(allbusiness)(profanity)Hello <Commander>.",)
    )
    assert validate(text, rules) == []


# ---------------------------------------------------------------------------
# Tokens and delivery tokens
# ---------------------------------------------------------------------------


def test_delivery_tokens_forbidden():
    tag = "MiningCoreDetected"
    cases = (
        "Hello <STYLE:amused> there.",
        "Hello <LAUGH> there.",
        "Hello <SIGH> there.",
        "Hello <BREATH> there.",
        "Hello <CLEARTHROAT> there.",
        "Hello <COUGH> there.",
        "Hello <YAWN> there.",
        "Hello <laugh> there.",
    )
    for line in cases:
        findings = validate(
            family_text(tag, (line,)), rules_for((tag, 1))
        )
        assert codes(findings) == ["delivery_token_forbidden"], (
            line,
            findings,
        )
        assert findings[0].level == "error"
        assert "line 4" in findings[0].message


def test_token_unknown_helper_and_bogus():
    tag = "MiningCoreDetected"
    for token in ("CustomStronghold", "Bogus"):
        findings = validate(
            family_text(tag, (f"<Commander>, use <{token}>.",)),
            rules_for((tag, 1)),
        )
        assert codes(findings) == ["token_unknown"], token
        assert findings[0].level == "error"
        assert token in findings[0].message
        assert "line 4" in findings[0].message


def test_allowed_tokens_per_tag_and_globals():
    cases = (
        ("MiningCoreDetected", ("<$coreMaterial>",)),
        (
            "DisplayingHotspotSearchResults",
            ("<$parmSignalType>",),
        ),
        (
            "MiningProspectorReport",
            ("<$contentlevel>", "<materialPercentages>"),
        ),
        ("JoinedTelepresenceSession", ("<$hostCommander>",)),
        ("CustomScanDetected2", ("<pirateName>",)),
        (
            "RemainingNeutronWaypointsAndJumpsInRoute",
            ("<$waypointsRemaining>", "<$jumpsremaining>"),
        ),
    )
    for tag, tokens in cases:
        lines = tuple(f"Value {token} here." for token in tokens)
        findings = validate(
            family_text(tag, lines), rules_for((tag, len(lines)))
        )
        assert findings == [], (tag, findings)

    global_tag = "MiningCoreDetected"
    lines = (
        "Hello <Commander>.",
        "Hello <shipAIName>.",
        "Hello <fcCaptain>.",
        "Hello <fcRefuel>.",
    )
    assert (
        validate(
            family_text(global_tag, lines),
            rules_for((global_tag, len(lines))),
        )
        == []
    )

    findings = validate(
        family_text(global_tag, ("<Bogus>",)),
        rules_for((global_tag, 1)),
    )
    assert codes(findings) == ["token_unknown"]

    # Resolution is case-insensitive.
    assert (
        validate(
            family_text(
                "MiningProspectorReport", ("<MATERIALPERCENTAGES>",)
            ),
            rules_for(("MiningProspectorReport", 1)),
        )
        == []
    )


def test_master_tokens_extend_allowed_tokens():
    tag = "MiningCoreDetected"
    text = family_text(tag, ("<Commander>, new <NewToken>.",))
    rules = rules_for((tag, 1))

    findings = validate(text, rules, master_present=True)
    assert codes(findings) == ["token_unknown"]

    findings = validate(
        text,
        rules,
        master_present=True,
        master_tokens={tag: {"NewToken"}},
    )
    assert findings == []


# ---------------------------------------------------------------------------
# Counts, duplicates, terms and ASCII
# ---------------------------------------------------------------------------


def test_count_tag_missing_wrong_and_zero_target():
    tag = "MiningCoreDetected"

    findings = validate("", rules_for((tag, 1)))
    assert codes(findings) == ["count_tag"]
    assert tag in findings[0].message
    assert "missing" in findings[0].message

    text = family_text(tag, ("<Commander>, one.", "<Commander>, two."))
    findings = validate(text, rules_for((tag, 1)))
    assert codes(findings) == ["count_tag"]
    assert "line 3" in findings[0].message
    assert "2 phrase line(s), target is 1" in findings[0].message

    text = family_text(tag, ("<Commander>, one.",))
    findings = validate(text, rules_for((tag, 0)))
    assert codes(findings) == ["count_tag"]
    assert "line 3" in findings[0].message
    assert "target is 0" in findings[0].message

    assert validate("", rules_for((tag, 0))) == []


def test_duplicate_within_tag_and_not_across_tags():
    tag = "MiningCoreDetected"
    text = family_text(
        tag,
        ("<Commander>, repeat this.", "<Commander>, repeat this."),
    )
    findings = validate(text, rules_for((tag, 2)))
    assert codes(findings) == ["duplicate"]
    assert "line 5" in findings[0].message
    assert "@" + tag in findings[0].message

    other = "MiningProspectorReport"
    rules = rules_for((tag, 1), (other, 1))
    text = (
        family_text(tag, ("<Commander>, same line.",))
        + "\n"
        + family_text(other, ("<Commander>, same line.",))
    )
    assert validate(text, rules) == []


def test_banned_word_and_canon_meta():
    tag = "MiningCoreDetected"

    findings = validate(
        family_text(tag, ("<Commander>, this is frank.",)),
        rules_for((tag, 1), banned_words=("frank",)),
    )
    assert codes(findings) == ["banned_word"]
    assert "frank" in findings[0].message
    assert "line 4" in findings[0].message

    assert (
        validate(
            family_text(tag, ("<Commander>, frankly no.",)),
            rules_for((tag, 1), banned_words=("frank",)),
        )
        == []
    )

    # Tokens are stripped before the word scan.
    assert (
        validate(
            family_text(tag, ("<Commander>, use <cmdrname>.",)),
            rules_for((tag, 1), banned_words=("cmdrname",)),
        )
        == []
    )

    findings = validate(
        family_text(tag, ("<Commander>, the player returns.",)),
        rules_for((tag, 1), canon_as_reality=True),
    )
    assert codes(findings) == ["canon_meta"]
    assert "player" in findings[0].message
    assert findings[0].level == "error"

    assert (
        validate(
            family_text(tag, ("<Commander>, the player returns.",)),
            rules_for((tag, 1), canon_as_reality=False),
        )
        == []
    )


def test_ascii_rejects_non_ascii_content_lines_only():
    tag = "MiningCoreDetected"
    text = family_text(tag, ("<Commander>, welcome \u2014 aboard.",))
    findings = validate(text, rules_for((tag, 1)))
    assert codes(findings) == ["ascii"]
    assert "line 4" in findings[0].message
    assert "U+2014" in findings[0].message
    assert "@" + tag in findings[0].message

    clean = family_text(tag, ("<Commander>, welcome aboard.",))
    assert validate(clean, rules_for((tag, 1))) == []

    for suffix, code_point in (("\t", "U+0009"), ("\u00a0", "U+00A0")):
        findings = validate(
            family_text(tag, ("<Commander>, welcome aboard." + suffix,)),
            rules_for((tag, 1)),
        )
        assert codes(findings) == ["ascii"], repr(suffix)
        assert code_point in findings[0].message


# ---------------------------------------------------------------------------
# Live mode
# ---------------------------------------------------------------------------


def test_live_mode_tag_conflict_and_foreign_blocks():
    tag = "MiningCoreDetected"

    foreign = (
        "<!-- Prompted-By: Other\n"
        "<!-- Authored-By: 🤖 OpenCode (model#high) using "
        "other-skill@4.0.1\n"
        f"@{tag}\n"
        "<Commander>, <Bogus>.\n"
    )
    findings = validate(
        foreign, rules_for(), master_present=True, live=True
    )
    assert codes(findings) == ["tag_conflict"]
    assert findings[0].level == "error"
    assert "line 3" in findings[0].message
    assert "@" + tag in findings[0].message

    station = (
        "<!-- Prompted-By: Other\n"
        "<!-- Authored-By: 🤖 OpenCode (model#high) using "
        "edcopilot-space-station-chatter@4.0.1\n"
        f"@{tag}\n"
        "<Commander>, <Bogus>.\n"
    )
    findings = validate(
        station, rules_for(), master_present=True, live=True
    )
    assert codes(findings) == ["tag_conflict"]

    findings = validate(
        f"@{tag}\n<Commander>, hello.\n",
        rules_for(),
        master_present=True,
        live=True,
    )
    assert codes(findings) == ["tag_conflict"]

    duplicated = (
        family_text(tag, ("<Commander>, one.",))
        + "\n"
        + family_text(tag, ("<Commander>, two.",))
    )
    findings = validate(
        duplicated,
        rules_for((tag, 1)),
        master_present=True,
        live=True,
    )
    assert codes(findings) == ["tag_conflict"]


def test_live_mode_ignores_unowned_blocks_and_user_lines():
    tag = "MiningCoreDetected"
    prompted, authored = render_attribution(
        PROMPTED_BY, MODEL, THINKING, VERSION
    )
    text = (
        "<!-- user header\n"
        "@RandomShipName\n"
        "Unowned <weird> [example] {5}\u0001\n"
        "\n"
        "<!-- Prompted-By: Other\n"
        "<!-- Authored-By: 🤖 OpenCode (model#high) using "
        "edcopilot-space-station-chatter@4.0.1\n"
        "@StationChatterDockingRequest\n"
        "<callsign> Station <alsounknown>.\n"
        "\n"
        "<!-- Prompted-By: Other\n"
        "<!-- Authored-By: 🤖 OpenCode (model#high) using "
        "edcopilot-fleet-carrier-chatter@4.0.1\n"
        "@FleetCarrierOwnerWelcome\n"
        "<Commandar> <notatoken>.\n"
        "\n"
        "@SomeUserTag<~>Test System\n"
        "UPDATEDB\n"
        "\n"
        f"{prompted}\n"
        f"{authored}\n"
        f"@{tag}\n"
        "<Commander>, <Bogus>.\n"
    )
    findings = validate(
        text,
        rules_for((tag, 1)),
        master_present=True,
        live=True,
    )
    assert codes(findings) == ["token_unknown"]
    assert "Bogus" in findings[0].message
    assert "@" + tag in findings[0].message


def test_live_mode_does_not_require_missing_owned_tags():
    tag = "MiningCoreDetected"
    other = "FSSEarthlikeWorldDiscovered"
    text = family_text(
        tag, ("<Commander>, core detected: <$coreMaterial>.",)
    )
    rules = rules_for((tag, 1), (other, 1))
    findings = validate(
        text, rules, master_present=True, live=True
    )
    assert findings == []


def test_live_mode_with_no_attributed_blocks_skips_filter_counts():
    tag = "MiningCoreDetected"
    rules = rules_for(
        (tag, 2), filters=(FilterQuota(name="profanity", count=2),)
    )
    findings = validate_events_content(
        "",
        rules,
        master_tokens={},
        master_present=True,
        live=True,
    )
    assert findings == []


def test_live_mode_checks_filter_counts_over_attributed_blocks_only():
    tag = "MiningCoreDetected"
    rules = rules_for(
        (tag, 2), filters=(FilterQuota(name="profanity", count=2),)
    )
    prompted, authored = render_attribution(
        PROMPTED_BY, MODEL, THINKING, VERSION
    )
    text = (
        "<!-- Prompted-By: Other\n"
        "<!-- Authored-By: 🤖 OpenCode (model#high) using "
        "other-skill@4.0.1\n"
        "@FleetCarrierOwnerWelcome\n"
        "(profanity)Unowned line one.\n"
        "(profanity)Unowned line two.\n"
        "\n"
        f"{prompted}\n"
        f"{authored}\n"
        f"@{tag}\n"
        "(profanity)One <Commander>.\n"
        "<Commander>, two.\n"
    )
    findings = validate(
        text, rules, master_present=True, live=True
    )
    assert codes(findings) == ["filter_count"]
    assert (
        findings[0].message
        == "filter (profanity): 1 line(s), planned 2"
    )
