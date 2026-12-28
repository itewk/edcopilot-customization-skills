"""Hermetic tests for the station-events content validator.

:func:`edcsc.validate.events_checks.validate_events_content` is pure over the
file text and the events rules: every test builds its file with the real
attribution renderer and checks finding levels, codes and message fragments.
No network, no real EDCoPilot folders, ``tmp_path`` never needed.
"""

from __future__ import annotations

from edcsc.common.attribution import render_attribution
from edcsc.state.events_rules import (
    EventsTheme,
    TargetOverride,
    default_events_rules,
)
from edcsc.validate.events_checks import (
    EVENT_SHAPES,
    FORCE_TANNOY_TAGS,
    OWNED_TAGS,
    allowed_event_voices,
    validate_events_content,
)

PROMPTED_BY = "CMDR Example"
MODEL = "opencode/flash"
THINKING = "high"
VERSION = "1.0.0"


def base_rules(**overrides):
    """Default events rules with one phrase per tag unless overridden."""
    rules = default_events_rules()
    rules.target_total = 1  # one line per tag unless overridden
    for key, value in overrides.items():
        setattr(rules, key, value)
    return rules


def single_tag_rules(tag, count=1, **overrides):
    """Rules targeting only ``tag`` with ``count`` lines; all else is 0."""
    return base_rules(
        target_total=0,
        target_overrides=[TargetOverride(pattern=tag, count=count)],
        **overrides,
    )


def family_text(
    tag="StationChatterDockingRequest",
    lines=("Control, this is <callsign>.",),
    *,
    replace=False,
    attributed=True,
):
    """Build one family block: attribution pair + @tag + optional REPLACE."""
    parts: list[str] = []
    if attributed:
        parts.extend(render_attribution(PROMPTED_BY, MODEL, THINKING, VERSION))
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


def clean_line_for(tag):
    """A valid one-line phrase for ``tag`` under the default rules."""
    shape = EVENT_SHAPES[tag]
    if shape == "plain":
        return "Control, this is <callsign>."
    voices = sorted(allowed_event_voices(tag))
    voice = voices[0] if voices else "ship1"
    if tag == "SocialSpaceChatterAds":
        voice = "AdVoice2"
    if tag in FORCE_TANNOY_TAGS:
        return f"[<{voice}>] (forcetannoy) Welcome to <stationname>."
    return f"[<{voice}>] Welcome to <stationname>."


def full_clean_family_text():
    """A family file with one valid phrase for every owned tag."""
    blocks = []
    for tag in OWNED_TAGS:
        blocks.append(family_text(tag, (clean_line_for(tag),)))
    return "\n".join(blocks)


# ---------------------------------------------------------------------------
# Clean and counts
# ---------------------------------------------------------------------------


def test_clean_family_passes():
    text = full_clean_family_text()
    findings = validate(text, base_rules(), master_present=True)
    assert findings == []


def test_count_tag_missing_present_and_mismatch():
    # Missing block for target > 0.
    rules = single_tag_rules("StationChatterDockingRequest", count=1)
    findings = validate("", rules)
    count_findings = by_code(findings, "count_tag")
    assert len(count_findings) == 1
    assert "StationChatterDockingRequest" in count_findings[0].message
    assert count_findings[0].level == "error"

    # Phrase count differs from the target.
    text = family_text(
        "StationChatterDockingRequest",
        ("Control, this is <callsign>.", "Stand by, <callsign>."),
    )
    findings = validate(text, single_tag_rules("StationChatterDockingRequest", 1))
    count_findings = by_code(findings, "count_tag")
    assert len(count_findings) == 1
    assert "line 3" in count_findings[0].message
    assert "@StationChatterDockingRequest" in count_findings[0].message

    # Block present for target 0.
    findings = validate(
        family_text("StationChatterDockingRequest"),
        single_tag_rules("StationChatterDockingRequest", 0),
    )
    count_findings = by_code(findings, "count_tag")
    assert len(count_findings) == 1
    assert "line 3" in count_findings[0].message

    # No block and target 0 is fine (all other tags are 0 here).
    findings = validate("", single_tag_rules("StationChatterDockingRequest", 0))
    assert by_code(findings, "count_tag") == []


def test_rules_problems_and_parser_findings_are_reported():
    tag = "StationChatterDockingRequest"
    findings = validate(family_text(tag), base_rules(target_total=-1))
    assert "rules" in codes(findings)

    text = "stray content\n\n" + family_text(tag)
    findings = validate(text, single_tag_rules(tag), master_present=False)
    order = codes(findings)
    assert order[0] == "master_missing"
    assert "outside_block" in order


# ---------------------------------------------------------------------------
# REPLACE
# ---------------------------------------------------------------------------


def test_replace_codes():
    tag = "StationChatterDockingRequest"

    # replace_shipped false + REPLACE -> replace_unexpected.
    findings = validate(
        family_text(tag, replace=True),
        single_tag_rules(tag, replace_shipped=False),
    )
    unexpected = by_code(findings, "replace_unexpected")
    assert len(unexpected) == 1
    assert "line 4" in unexpected[0].message
    assert "@" + tag in unexpected[0].message

    # replace_shipped true + first-line REPLACE -> clean.
    findings = validate(
        family_text(tag, replace=True),
        single_tag_rules(tag, replace_shipped=True),
    )
    assert findings == []

    # replace_shipped true + no REPLACE -> replace_missing.
    findings = validate(
        family_text(tag, ("Control, this is <callsign>.",)),
        single_tag_rules(tag, replace_shipped=True),
    )
    missing = by_code(findings, "replace_missing")
    assert len(missing) == 1
    assert "line 3" in missing[0].message

    # replace_shipped true + REPLACE after the first content line.
    findings = validate(
        family_text(
            tag,
            ("Control, this is <callsign>.", "REPLACE"),
            replace=False,
        ),
        single_tag_rules(tag, replace_shipped=True),
    )
    position = by_code(findings, "replace_position")
    assert len(position) == 1
    assert "line 5" in position[0].message

    # replace_shipped true + repeated REPLACE.
    prompted, authored = render_attribution(PROMPTED_BY, MODEL, THINKING, VERSION)
    doubled = "\n".join(
        [prompted, authored, f"@{tag}", "REPLACE", "REPLACE", "Control."]
    ) + "\n"
    findings = validate(doubled, single_tag_rules(tag, replace_shipped=True))
    assert len(by_code(findings, "replace_position")) == 1


# ---------------------------------------------------------------------------
# Shapes and voices
# ---------------------------------------------------------------------------


def test_plain_tag_with_voice_is_voice_shape():
    tag = "StationChatterDockingRequest"
    text = family_text(tag, ("[<stationname>] Control, this is <callsign>.",))
    findings = validate(text, single_tag_rules(tag))
    shape = by_code(findings, "voice_shape")
    assert len(shape) == 1
    assert "line 4" in shape[0].message
    assert "@" + tag in shape[0].message


def test_voice_led_requires_leading_allowed_voice():
    tag = "StationDockedRepIsAllied"

    # Starts with an allowed voice -> clean.
    findings = validate(
        family_text(tag, ("[<stationname>] Welcome, <cmdrname>.",)),
        single_tag_rules(tag),
    )
    assert by_code(findings, "voice_shape") == []

    # No leading voice -> voice_shape.
    findings = validate(
        family_text(tag, ("Welcome, <cmdrname>.",)),
        single_tag_rules(tag),
    )
    assert len(by_code(findings, "voice_shape")) == 1

    # Not an allowed voice -> voice_shape (and voice_unknown).
    findings = validate(
        family_text(tag, ("[<ship1>] Welcome, <cmdrname>.",)),
        single_tag_rules(tag),
    )
    assert len(by_code(findings, "voice_shape")) == 1
    assert len(by_code(findings, "voice_unknown")) == 1

    # A leading filter marker is stripped before the shape check, so this is
    # filter_position, not voice_shape.
    findings = validate(
        family_text(tag, ("(forcetannoy)[<stationname>] Welcome, <cmdrname>.",)),
        single_tag_rules(tag),
    )
    assert "voice_shape" not in codes(findings)
    assert "filter_position" in codes(findings)


def test_mixed_allows_plain_and_inline_voice():
    tag = "StationChatterMisc"
    text = family_text(
        tag,
        (
            "Plain line without a voice.",
            "Traffic: [<ship1>] welcome [<stationname>].",
        ),
    )
    findings = validate(text, single_tag_rules(tag, count=2))
    assert "voice_shape" not in codes(findings)
    assert "voice_unknown" not in codes(findings)
    assert findings == []


def test_voice_name_with_whitespace():
    tag = "StationChatterMisc"
    text = family_text(tag, ("[<ship 1>] Hello.",))
    findings = validate(text, single_tag_rules(tag))
    names = by_code(findings, "voice_name")
    assert len(names) == 1
    assert names[0].level == "error"
    assert "line 4" in names[0].message
    assert "@" + tag in names[0].message


def test_voice_unknown_error_and_warning_without_master():
    tag = "StationChatterMisc"
    text = family_text(tag, ("[<bogusvoice>] Hello.",))
    rules = single_tag_rules(tag)

    findings = validate(text, rules, master_present=True)
    unknown = by_code(findings, "voice_unknown")
    assert len(unknown) == 1
    assert unknown[0].level == "error"
    assert "line 4" in unknown[0].message
    assert "@" + tag in unknown[0].message

    findings = validate(text, rules, master_present=False)
    unknown = by_code(findings, "voice_unknown")
    assert len(unknown) == 1
    assert unknown[0].level == "warning"
    assert "master_missing" in codes(findings)


def test_token_unknown_error_and_warning_without_master():
    tag = "StationChatterDockingRequest"
    rules = single_tag_rules(tag)

    findings = validate(
        family_text(tag, ("Token <notatoken> here.",)),
        rules,
        master_present=True,
    )
    unknown = by_code(findings, "token_unknown")
    assert len(unknown) == 1
    assert unknown[0].level == "error"
    assert "line 4" in unknown[0].message
    assert "@" + tag in unknown[0].message

    findings = validate(
        family_text(tag, ("Token <notatoken> here.",)),
        rules,
        master_present=False,
    )
    unknown = by_code(findings, "token_unknown")
    assert len(unknown) == 1
    assert unknown[0].level == "warning"
    assert "master_missing" in codes(findings)

    # A known global token is clean with the master present.
    findings = validate(
        family_text(tag, ("Control, this is <callsign>.",)),
        rules,
        master_present=True,
    )
    assert findings == []


def test_master_missing_warning():
    tag = "StationChatterDockingRequest"
    text = family_text(tag, ("Control, this is <callsign>.",))
    findings = validate(text, single_tag_rules(tag), master_present=False)
    missing = by_code(findings, "master_missing")
    assert len(missing) == 1
    assert missing[0].level == "warning"
    assert "master_missing" not in codes(
        validate(text, single_tag_rules(tag), master_present=True)
    )


# ---------------------------------------------------------------------------
# Filters and probability
# ---------------------------------------------------------------------------


def test_filter_unknown_banned_position_missing():
    # Unknown filter.
    mixed = "StationChatterMisc"
    findings = validate(
        family_text(mixed, ("[<ship1>] (bogusfilter)Hello.",)),
        single_tag_rules(mixed),
    )
    unknown = by_code(findings, "filter_unknown")
    assert len(unknown) == 1
    assert "bogusfilter" in unknown[0].message
    assert "line 4" in unknown[0].message

    # Banned filter.
    findings = validate(
        family_text(mixed, ("(allbusiness)Hello.",)),
        single_tag_rules(mixed),
    )
    banned = by_code(findings, "filter_banned")
    assert len(banned) == 1
    assert "allbusiness" in banned[0].message

    # Filter before the first voice tag.
    ads = "SocialSpaceChatterAds"
    findings = validate(
        family_text(ads, ("(forcetannoy)[<AdVoice2>] Fresh coffee.",)),
        single_tag_rules(ads),
    )
    position = by_code(findings, "filter_position")
    assert len(position) == 1
    assert "line 4" in position[0].message
    assert "filter_missing" not in codes(findings)
    assert "voice_shape" not in codes(findings)

    # Missing (forcetannoy) on a force-tannoy tag.
    findings = validate(
        family_text(ads, ("[<AdVoice2>] Fresh coffee.",)),
        single_tag_rules(ads),
    )
    missing = by_code(findings, "filter_missing")
    assert len(missing) == 1
    assert "@" + ads in missing[0].message

    # Filter after the voice tag on a normal tag is clean.
    findings = validate(
        family_text(
            mixed,
            ("[<ship1>] (alcohol)Welcome aboard.",),
        ),
        single_tag_rules(mixed),
    )
    assert by_code(findings, "filter_position") == []


def test_probability_prefix_only_in_misc():
    misc = "StationChatterMisc"

    findings = validate(
        family_text(misc, ("{3} Welcome aboard.",)),
        single_tag_rules(misc),
    )
    assert by_code(findings, "probability_forbidden") == []
    assert findings == []

    for bad in ("{0} Welcome aboard.", "{abc} Welcome aboard.", "{3 Welcome."):
        findings = validate(
            family_text(misc, (bad,)),
            single_tag_rules(misc),
        )
        assert len(by_code(findings, "probability_forbidden")) == 1, bad

    plain = "StationChatterDockingRequest"
    findings = validate(
        family_text(plain, ("{3} Control.",)),
        single_tag_rules(plain),
    )
    forbidden = by_code(findings, "probability_forbidden")
    assert len(forbidden) == 1
    assert "line 4" in forbidden[0].message
    assert "@" + plain in forbidden[0].message


def test_probability_prefix_does_not_hide_following_filters():
    misc = "StationChatterMisc"

    findings = validate(
        family_text(misc, ("{3} (allbusiness) Hello.",)),
        single_tag_rules(misc),
    )
    assert len(by_code(findings, "filter_banned")) == 1

    findings = validate(
        family_text(misc, ("{3} (bogus)Hello.",)),
        single_tag_rules(misc),
    )
    assert len(by_code(findings, "filter_unknown")) == 1

    findings = validate(
        family_text(misc, ("{3} (alcohol)[<ship1>] Hello.",)),
        single_tag_rules(misc),
    )
    assert len(by_code(findings, "filter_position")) == 1

    findings = validate(
        family_text(misc, ("{3} (alcohol)Hello.",)),
        single_tag_rules(misc, banned_words=["alcohol"]),
    )
    assert by_code(findings, "banned_word") == []


# ---------------------------------------------------------------------------
# File markers, duplicates, terms, ASCII
# ---------------------------------------------------------------------------


def test_example_wrapper_and_updatedb_forbidden():
    tag = "StationChatterDockingRequest"

    findings = validate(
        family_text(tag, ("[example]",)),
        single_tag_rules(tag),
    )
    wrapper = by_code(findings, "example_wrapper")
    assert len(wrapper) == 1
    assert "line 4" in wrapper[0].message

    findings = validate(
        family_text(tag, ("[\\example]",)),
        single_tag_rules(tag),
    )
    assert len(by_code(findings, "example_wrapper")) == 1

    findings = validate(
        family_text(tag, ("UPDATEDB",)),
        single_tag_rules(tag),
    )
    updatedb = by_code(findings, "updatedb_forbidden")
    assert len(updatedb) == 1
    assert "line 4" in updatedb[0].message
    assert "@" + tag in updatedb[0].message


def test_duplicate_within_tag():
    tag = "StationChatterDockingRequest"
    findings = validate(
        family_text(tag, ("Repeat this.", "Repeat this.")),
        single_tag_rules(tag, count=2),
    )
    duplicates = by_code(findings, "duplicate")
    assert len(duplicates) == 1
    assert "line 5" in duplicates[0].message
    assert "@" + tag in duplicates[0].message

    # The same line in two different tags is not a duplicate.
    rules = base_rules(
        target_total=0,
        target_overrides=[
            TargetOverride("StationChatterDockingRequest", 1),
            TargetOverride("StationChatterDockingStandby", 1),
        ],
    )
    text = "\n".join(
        [
            family_text("StationChatterDockingRequest", ("Same line.",)).rstrip(
                "\n"
            ),
            "",
            family_text("StationChatterDockingStandby", ("Same line.",)),
        ]
    )
    findings = validate(text, rules)
    assert by_code(findings, "duplicate") == []


def test_banned_word_and_canon_meta():
    tag = "StationChatterDockingRequest"

    findings = validate(
        family_text(tag, ("This is frank.",)),
        single_tag_rules(tag, banned_words=["frank"]),
    )
    banned = by_code(findings, "banned_word")
    assert len(banned) == 1
    assert "frank" in banned[0].message
    assert "line 4" in banned[0].message

    # Whole-word only.
    findings = validate(
        family_text(tag, ("Frankly, no.",)),
        single_tag_rules(tag, banned_words=["frank"]),
    )
    assert by_code(findings, "banned_word") == []

    # Tokens are stripped before the word scan.
    findings = validate(
        family_text(tag, ("Use <callsign> now.",)),
        single_tag_rules(tag, banned_words=["callsign"]),
    )
    assert by_code(findings, "banned_word") == []

    # Canon meta-terms only when canon_as_reality is true.
    findings = validate(
        family_text(tag, ("The player returns.",)),
        single_tag_rules(tag, canon_as_reality=True),
    )
    canon = by_code(findings, "canon_meta")
    assert len(canon) == 1
    assert "player" in canon[0].message
    assert canon[0].level == "error"

    findings = validate(
        family_text(tag, ("The player returns.",)),
        single_tag_rules(tag, canon_as_reality=False),
    )
    assert by_code(findings, "canon_meta") == []


def test_ascii_rejects_non_ascii_content_line():
    tag = "StationChatterDockingRequest"
    text = family_text(tag, ("Control \u2014 this is <callsign>.",))
    findings = validate(text, single_tag_rules(tag))
    ascii_findings = by_code(findings, "ascii")
    assert len(ascii_findings) == 1
    assert "line 4" in ascii_findings[0].message
    assert "@" + tag in ascii_findings[0].message
    assert "U+2014" in ascii_findings[0].message
    # The attribution comment line carries the robot emoji and is not content.
    assert len(ascii_findings) == 1


def test_ascii_catches_trailing_tab_and_nbsp():
    tag = "StationChatterDockingRequest"

    for suffix, code_point in (("\t", "U+0009"), ("\u00a0", "U+00A0")):
        text = family_text(tag, ("Control, this is <callsign>." + suffix,))
        findings = validate(text, single_tag_rules(tag))
        ascii_findings = by_code(findings, "ascii")
        assert len(ascii_findings) == 1, repr(suffix)
        assert code_point in ascii_findings[0].message
        assert "line 4" in ascii_findings[0].message


# ---------------------------------------------------------------------------
# Live mode and master observations
# ---------------------------------------------------------------------------


def test_live_mode_reports_tag_conflict_for_foreign_owned_block():
    tag = "StationChatterDockingRequest"
    foreign = (
        "<!-- Prompted-By: Other\n"
        "<!-- Authored-By: 🤖 OpenCode (model#high) using other-skill@1.0.0\n"
        f"@{tag}\n"
        "Foreign content <notatoken>.\n"
    )
    findings = validate(
        foreign,
        base_rules(),
        master_present=True,
        live=True,
    )
    conflicts = by_code(findings, "tag_conflict")
    assert len(conflicts) == 1
    assert conflicts[0].level == "error"
    assert "line 3" in conflicts[0].message
    assert "@" + tag in conflicts[0].message
    # Content checks are skipped for the conflicting block.
    assert "token_unknown" not in codes(findings)

    # A live owned block with no attribution above it is also a conflict.
    unattributed = f"@{tag}\nSome content.\n"
    findings = validate(
        unattributed,
        base_rules(),
        master_present=True,
        live=True,
    )
    assert len(by_code(findings, "tag_conflict")) == 1

    # Two attributed blocks for one tag -> tag_conflict on the second.
    duplicated = family_text(tag, ("First.",)) + "\n" + family_text(tag, ("Second.",))
    findings = validate(
        duplicated,
        base_rules(),
        master_present=True,
        live=True,
    )
    assert len(by_code(findings, "tag_conflict")) == 1


def test_live_mode_validates_only_attributed_owned_blocks():
    tag = "StationChatterDockingRequest"
    prompted, authored = render_attribution(PROMPTED_BY, MODEL, THINKING, VERSION)
    text = (
        "<!-- user header\n"
        "@RandomShipName\n"
        "Unowned <weird> [example] \U0001f680\n"
        "\n"
        f"{prompted}\n"
        f"{authored}\n"
        f"@{tag}\n"
        "Control, this is <notatoken>.\n"
        "\n"
        "<!-- Prompted-By: Other\n"
        "<!-- Authored-By: 🤖 OpenCode (model#high) using other-skill@1.0.0\n"
        "@StationChatterDockingStandby\n"
        "Standby <alsounknown>.\n"
    )

    findings = validate(
        text,
        base_rules(),
        master_present=True,
        live=True,
    )

    # The valid attributed owned block gets content checks.
    tokens = by_code(findings, "token_unknown")
    assert len(tokens) == 1
    assert "notatoken" in tokens[0].message
    assert "@" + tag in tokens[0].message
    assert "Standby" not in tokens[0].message
    # The unowned block is ignored (no ascii/example/token findings for it).
    # The foreign owned block is a conflict only (no token findings).
    assert [finding.code for finding in findings] == [
        "tag_conflict",
        "token_unknown",
    ]


def test_live_mode_does_not_require_missing_tags():
    tag = "StationChatterDockingRequest"
    text = family_text(tag, ("Control, this is <callsign>.",))
    findings = validate(
        text,
        base_rules(),  # target_total = 1 for all 34 tags
        master_present=True,
        live=True,
    )
    assert by_code(findings, "count_tag") == []
    assert findings == []


def test_master_observations_extend_allowed_tokens_and_voices():
    tag = "StationDockedRepIsAllied"
    text = family_text(tag, ("[<newvoice>] New <newtoken>.",))
    rules = single_tag_rules(tag)

    findings = validate(text, rules, master_present=True)
    assert "voice_unknown" in codes(findings)
    assert "token_unknown" in codes(findings)

    findings = validate(
        text,
        rules,
        master_present=True,
        master_tokens={tag: {"newtoken"}},
        master_voices={tag: {"newvoice"}},
    )
    assert findings == []


def test_unallocated_shared_theme_surfaces_as_rules_finding():
    tag = "StationDockedRepIsAllied"
    rules = single_tag_rules(tag)
    rules.themes = [EventsTheme(name="shared", description="Shared theme.")]
    text = family_text(tag, ("Control, this is <callsign>.",))

    findings = validate(text, rules, master_present=True)
    rules_findings = by_code(findings, "rules")
    assert any(
        "neither count nor percent" in finding.message
        for finding in rules_findings
    )
