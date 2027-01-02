"""Hermetic tests for the fleet-carrier-events content validator.

:func:`edcfc.validate.checks.validate_events_content` is pure over the file
text and the rules: every test builds its file with the real attribution
renderer and checks finding levels, codes and message fragments. No network,
no real EDCoPilot folders, ``tmp_path`` never needed.
"""

from __future__ import annotations

from edcfc.common.attribution import render_attribution
from edcfc.state.rules import (
    TargetOverride,
    default_rules,
    effective_target,
)
from edcfc.state.tags import FORCE_TANNOY_TAGS, OWNED_TAGS
from edcfc.validate.checks import validate_events_content

PROMPTED_BY = "CMDR Example"
MODEL = "opencode/flash"
THINKING = "high"
VERSION = "4.0.1"


def base_rules(**overrides):
    """Default rules with one phrase per tag unless overridden."""
    rules = default_rules()
    rules.target_total = 1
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
    tag,
    lines,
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
    """A valid one-line phrase for ``tag``."""
    if tag in FORCE_TANNOY_TAGS:
        return "[<advoice1>] (forcetannoy) Special offer aboard <stationname>."
    if tag.startswith("SocialSpaceChatterOwnFC"):
        return "[<ship1>] Back aboard <stationname>."
    if tag.startswith("FleetCarrierOwner"):
        return "[<fccaptain>] Welcome to <stationname>."
    return "[<stationname>] Welcome to <stationname>."


def full_clean_family_text():
    """A family file with one valid phrase for every targetable owned tag.

    Under the default Exclusive own-FC modes the two Additional tags have
    effective target 0, so a valid default-mode family has no blocks for them.
    """
    rules = default_rules()
    return "\n".join(
        family_text(tag, (clean_line_for(tag),))
        for tag in OWNED_TAGS
        if effective_target(rules, tag) != 0
    )


# ---------------------------------------------------------------------------
# Clean and counts
# ---------------------------------------------------------------------------


def test_clean_family_passes():
    text = full_clean_family_text()
    findings = validate(text, base_rules(), master_present=True)
    assert findings == []

    # target_total=0 with overrides for the two tags that have blocks.
    ads = "SocialSpaceChatterAdsOwnFCExclusive"
    rules = base_rules(
        target_total=0,
        target_overrides=[
            TargetOverride(pattern="FleetCarrierOwnerWelcome", count=1),
            TargetOverride(pattern=ads, count=1),
        ],
    )
    text = "\n".join(
        [
            family_text(
                "FleetCarrierOwnerWelcome",
                ("[<fccaptain>] Welcome to <stationname>.",),
            ),
            family_text(ads, (clean_line_for(ads),)),
        ]
    )
    assert validate(text, rules, master_present=True) == []


def test_count_tag_missing_present_and_mismatch():
    tag = "FleetCarrierOwnerWelcome"

    # Missing block for target > 0.
    findings = validate("", single_tag_rules(tag, count=1))
    count_findings = by_code(findings, "count_tag")
    assert len(count_findings) == 1
    assert tag in count_findings[0].message
    assert count_findings[0].level == "error"

    # Phrase count differs from the target.
    text = family_text(
        tag,
        (
            "[<fccaptain>] Welcome to <stationname>.",
            "[<fccaptain>] Stand by, <cmdrname>.",
        ),
    )
    findings = validate(text, single_tag_rules(tag, 1))
    count_findings = by_code(findings, "count_tag")
    assert len(count_findings) == 1
    assert "line 3" in count_findings[0].message
    assert "@" + tag in count_findings[0].message

    # Block present for target 0.
    findings = validate(
        family_text(tag, ("[<fccaptain>] Welcome to <stationname>.",)),
        single_tag_rules(tag, 0),
    )
    count_findings = by_code(findings, "count_tag")
    assert len(count_findings) == 1
    assert "line 3" in count_findings[0].message

    # No block and target 0 is fine (all other tags are 0 here).
    findings = validate("", single_tag_rules(tag, 0))
    assert by_code(findings, "count_tag") == []


def test_rules_problems_and_parser_findings_are_reported():
    tag = "FleetCarrierOwnerWelcome"
    findings = validate(
        family_text(tag, ("[<fccaptain>] Welcome to <stationname>.",)),
        base_rules(target_total=-1),
    )
    assert "rules" in codes(findings)

    text = (
        "stray content\n\n"
        + family_text(tag, ("[<fccaptain>] Welcome to <stationname>.",))
    )
    findings = validate(
        text,
        single_tag_rules(tag),
        master_present=False,
    )
    order = codes(findings)
    assert order[0] == "master_missing"
    assert "outside_block" in order


# ---------------------------------------------------------------------------
# REPLACE
# ---------------------------------------------------------------------------


def test_replace_codes():
    tag = "FleetCarrierOwnerOnDeck"
    clean = "[<fccaptain>] Welcome aboard."

    # replace_shipped false + REPLACE -> replace_unexpected.
    findings = validate(
        family_text(tag, (clean,), replace=True),
        single_tag_rules(tag, replace_shipped=False),
    )
    unexpected = by_code(findings, "replace_unexpected")
    assert len(unexpected) == 1
    assert "line 4" in unexpected[0].message
    assert "@" + tag in unexpected[0].message

    # replace_shipped true + first-line REPLACE -> clean.
    findings = validate(
        family_text(tag, (clean,), replace=True),
        single_tag_rules(tag, replace_shipped=True),
    )
    assert findings == []

    # replace_shipped true + no REPLACE -> replace_missing.
    findings = validate(
        family_text(tag, (clean,)),
        single_tag_rules(tag, replace_shipped=True),
    )
    missing = by_code(findings, "replace_missing")
    assert len(missing) == 1
    assert "line 3" in missing[0].message

    # replace_shipped true + REPLACE after the first content line.
    findings = validate(
        family_text(tag, (clean, "REPLACE"), replace=False),
        single_tag_rules(tag, replace_shipped=True),
    )
    position = by_code(findings, "replace_position")
    assert len(position) == 1
    assert "line 5" in position[0].message

    # replace_shipped true + repeated REPLACE.
    prompted, authored = render_attribution(
        PROMPTED_BY, MODEL, THINKING, VERSION
    )
    doubled = "\n".join(
        [prompted, authored, f"@{tag}", "REPLACE", "REPLACE", clean]
    ) + "\n"
    findings = validate(doubled, single_tag_rules(tag, replace_shipped=True))
    assert len(by_code(findings, "replace_position")) == 1


# ---------------------------------------------------------------------------
# Voice-led shape, voices and tokens
# ---------------------------------------------------------------------------


def test_voice_led_requires_leading_allowed_voice():
    tag = "FleetCarrierOwnerDocked"

    # Starts with an allowed voice -> clean.
    findings = validate(
        family_text(tag, ("[<fccaptain>] Welcome, <cmdrname>.",)),
        single_tag_rules(tag),
    )
    assert by_code(findings, "voice_shape") == []

    # Voice resolution is case-insensitive.
    findings = validate(
        family_text(tag, ("[<FCCAPTAIN>] Welcome, <cmdrname>.",)),
        single_tag_rules(tag),
    )
    assert findings == []

    # No leading voice -> voice_shape.
    findings = validate(
        family_text(tag, ("Welcome, <cmdrname>.",)),
        single_tag_rules(tag),
    )
    shape = by_code(findings, "voice_shape")
    assert len(shape) == 1
    assert "line 4" in shape[0].message
    assert "@" + tag in shape[0].message

    # Not an allowed voice -> voice_shape (and voice_unknown).
    findings = validate(
        family_text(tag, ("[<ship1>] Welcome, <cmdrname>.",)),
        single_tag_rules(tag),
    )
    assert len(by_code(findings, "voice_shape")) == 1
    assert len(by_code(findings, "voice_unknown")) == 1

    # A leading filter marker is stripped before the shape check, so this is
    # filter_position, not voice_shape.
    ads = "SocialSpaceChatterAdsOwnFCExclusive"
    findings = validate(
        family_text(ads, ("(forcetannoy)[<AdVoice1>] Fresh coffee.",)),
        single_tag_rules(ads),
    )
    assert "voice_shape" not in codes(findings)
    assert "filter_position" in codes(findings)
    assert "filter_missing" not in codes(findings)

    # Whitespace in a voice name -> voice_name.
    findings = validate(
        family_text(tag, ("[<ship 1>] Welcome, <cmdrname>.",)),
        single_tag_rules(tag),
    )
    names = by_code(findings, "voice_name")
    assert len(names) == 1
    assert names[0].level == "error"
    assert "line 4" in names[0].message
    assert "@" + tag in names[0].message


def test_officer_token_usable_as_voice_and_inline():
    # Officer token as the voice, with an empty-wiki-token tag.
    tag = "FleetCarrierOwnerGeneralChatter"
    findings = validate(
        family_text(tag, ("[<fcRefuel>] Refuelling is available.",)),
        single_tag_rules(tag),
    )
    assert findings == []

    # Officer token inline in several tags.
    findings = validate(
        family_text(
            "FleetCarrierOwnerWelcome",
            ("[<fccaptain>] Visit <fcRefuel> for fuel.",),
        ),
        single_tag_rules("FleetCarrierOwnerWelcome"),
    )
    assert findings == []

    findings = validate(
        family_text(
            "SocialSpaceChatterOwnFCExclusive",
            ("[<ship1>] The <fcBartender> is open.",),
        ),
        single_tag_rules("SocialSpaceChatterOwnFCExclusive"),
    )
    assert findings == []

    # Unknown token error/warning.
    unknown_text = family_text(
        "FleetCarrierOwnerWelcome",
        ("[<fccaptain>] Use <bogus>.",),
    )
    rules = single_tag_rules("FleetCarrierOwnerWelcome")
    findings = validate(unknown_text, rules, master_present=True)
    unknown = by_code(findings, "token_unknown")
    assert len(unknown) == 1
    assert unknown[0].level == "error"
    assert "line 4" in unknown[0].message
    assert "@FleetCarrierOwnerWelcome" in unknown[0].message

    findings = validate(unknown_text, rules, master_present=False)
    unknown = by_code(findings, "token_unknown")
    assert len(unknown) == 1
    assert unknown[0].level == "warning"


def test_officer_roles_and_fccaptain_owner_side_only():
    # Officer roles are clean as voice and inline on owner-side tags.
    owner_cases = (
        (
            "FleetCarrierOwnerGeneralChatter",
            (
                "[<fcRefuel>] Refuelling is available.",
                "[<fccaptain>] Visit <fcRefuel> for fuel.",
            ),
        ),
        (
            "SocialSpaceChatterOwnFCExclusive",
            (
                "[<fcRefuel>] Refuelling is available.",
                "[<ship1>] Visit <fcRefuel> for fuel.",
            ),
        ),
    )
    for tag, lines in owner_cases:
        for line in lines:
            findings = validate(
                family_text(tag, (line,)),
                single_tag_rules(tag),
                master_present=True,
            )
            assert findings == [], (tag, line, findings)

    # The same officer role on visitor tags is rejected.
    for tag in ("WelcomeFleetCarrierVIP", "DockedFleetCarrierStandard"):
        rules = single_tag_rules(tag)
        findings = validate(
            family_text(tag, ("[<fcRefuel>] Refuelling is available.",)),
            rules,
            master_present=True,
        )
        voice_unknown = by_code(findings, "voice_unknown")
        assert len(voice_unknown) == 1, tag
        assert voice_unknown[0].level == "error"
        assert "fcRefuel" in voice_unknown[0].message

        findings = validate(
            family_text(tag, ("[<stationname>] Visit <fcRefuel> for fuel.",)),
            rules,
            master_present=True,
        )
        token_unknown = by_code(findings, "token_unknown")
        assert len(token_unknown) == 1, tag
        assert token_unknown[0].level == "error"
        assert "fcRefuel" in token_unknown[0].message

    # fcCaptain is owner-side only on visitor tags too.
    for tag in ("WelcomeFleetCarrierVIP", "DockedFleetCarrierStandard"):
        rules = single_tag_rules(tag)
        findings = validate(
            family_text(tag, ("[<fcOwnerCaptain>] <fcCaptain> on deck.",)),
            rules,
            master_present=True,
        )
        token_unknown = by_code(findings, "token_unknown")
        assert len(token_unknown) == 1, tag
        assert token_unknown[0].level == "error"
        assert "fcCaptain" in token_unknown[0].message
        assert by_code(findings, "voice_unknown") == []
        assert [
            finding for finding in findings if finding.level == "error"
        ] == token_unknown

        findings = validate(
            family_text(tag, ("[<fcCaptain>] Welcome aboard.",)),
            rules,
            master_present=True,
        )
        voice_unknown = by_code(findings, "voice_unknown")
        assert len(voice_unknown) == 1, tag
        assert voice_unknown[0].level == "error"
        assert "fcCaptain" in voice_unknown[0].message
        assert by_code(findings, "token_unknown") == []
        # The rejected voice also fails the voice-led shape check; nothing
        # else in the clean half is an error.
        error_codes = {
            finding.code for finding in findings if finding.level == "error"
        }
        assert error_codes == {"voice_unknown", "voice_shape"}

    # Visitor lines pass with fcOwnerCaptain and fcOwner.
    tag = "WelcomeFleetCarrierStandard"
    findings = validate(
        family_text(tag, ("[<fcOwnerCaptain>] Welcome, <fcOwner>.",)),
        single_tag_rules(tag),
        master_present=True,
    )
    assert findings == []


def test_dollar_token_supported():
    tag = "FleetCarrierOwnerDockingGranted"
    findings = validate(
        family_text(
            tag,
            ("[<fccaptain>] Proceed to pad <$padNum>, <cmdrname>.",),
        ),
        single_tag_rules(tag),
        master_present=True,
    )
    assert findings == []

    # $padNum is not in the baseline allowed set of other tags.
    findings = validate(
        family_text(
            "FleetCarrierOwnerWelcome",
            ("[<fccaptain>] Pad <$padNum>.",),
        ),
        single_tag_rules("FleetCarrierOwnerWelcome"),
        master_present=True,
    )
    unknown = by_code(findings, "token_unknown")
    assert len(unknown) == 1
    assert "$padNum" in unknown[0].message


def test_master_missing_warning_and_degraded_unknowns():
    tag = "FleetCarrierOwnerWelcome"
    text = family_text(tag, ("[<bogusvoice>] Use <notatoken>.",))
    rules = single_tag_rules(tag)

    findings = validate(text, rules, master_present=False)
    missing = by_code(findings, "master_missing")
    assert len(missing) == 1
    assert missing[0].level == "warning"
    assert findings[0].code == "master_missing"

    voice_unknown = by_code(findings, "voice_unknown")
    assert len(voice_unknown) == 1
    assert voice_unknown[0].level == "warning"

    token_unknown = by_code(findings, "token_unknown")
    assert len(token_unknown) == 1
    assert token_unknown[0].level == "warning"

    findings = validate(text, rules, master_present=True)
    assert by_code(findings, "master_missing") == []
    assert by_code(findings, "voice_unknown")[0].level == "error"
    assert by_code(findings, "token_unknown")[0].level == "error"


# ---------------------------------------------------------------------------
# Filters and probability
# ---------------------------------------------------------------------------


def test_filters_unknown_banned_missing():
    tag = "FleetCarrierOwnerWelcome"

    # Unknown filter.
    findings = validate(
        family_text(tag, ("[<fccaptain>] (bogusfilter)Welcome.",)),
        single_tag_rules(tag),
    )
    unknown = by_code(findings, "filter_unknown")
    assert len(unknown) == 1
    assert "bogusfilter" in unknown[0].message
    assert "line 4" in unknown[0].message

    # Banned filter.
    findings = validate(
        family_text(tag, ("[<fccaptain>] (allbusiness)Welcome.",)),
        single_tag_rules(tag),
    )
    banned = by_code(findings, "filter_banned")
    assert len(banned) == 1
    assert "allbusiness" in banned[0].message

    # Missing (forcetannoy) on an own-FC ads tag.
    ads = "SocialSpaceChatterAdsOwnFCExclusive"
    findings = validate(
        family_text(ads, ("[<AdVoice2>] Fresh coffee.",)),
        single_tag_rules(ads),
    )
    missing = by_code(findings, "filter_missing")
    assert len(missing) == 1
    assert "@" + ads in missing[0].message

    # Present (forcetannoy) after the voice tag is clean.
    findings = validate(
        family_text(ads, ("[<AdVoice2>] (forcetannoy) Fresh coffee.",)),
        single_tag_rules(ads),
    )
    assert findings == []

    # Filter before the first voice tag -> filter_position, not filter_missing.
    findings = validate(
        family_text(ads, ("(forcetannoy)[<AdVoice2>] Fresh coffee.",)),
        single_tag_rules(ads),
    )
    position = by_code(findings, "filter_position")
    assert len(position) == 1
    assert "line 4" in position[0].message
    assert "filter_missing" not in codes(findings)
    assert "voice_shape" not in codes(findings)

    # A filter after the voice tag on a normal tag is clean.
    findings = validate(
        family_text(tag, ("[<fccaptain>] (alcohol)Welcome.",)),
        single_tag_rules(tag),
    )
    assert by_code(findings, "filter_position") == []


def test_probability_forbidden_everywhere():
    tag = "FleetCarrierOwnerWelcome"
    findings = validate(
        family_text(tag, ("{5}[<fccaptain>] Welcome aboard.",)),
        single_tag_rules(tag),
    )
    forbidden = by_code(findings, "probability_forbidden")
    assert len(forbidden) == 1
    assert forbidden[0].level == "error"
    assert "line 4" in forbidden[0].message
    assert "@" + tag in forbidden[0].message

    other = "FleetCarrierOwnerGeneralChatter"
    for bad in ("{2}[<fccaptain>] Chatter.", "{bad}[<fccaptain>] Chatter."):
        findings = validate(
            family_text(other, (bad,)),
            single_tag_rules(other),
        )
        assert len(by_code(findings, "probability_forbidden")) == 1, bad


# ---------------------------------------------------------------------------
# File markers, duplicates, terms, ASCII
# ---------------------------------------------------------------------------


def test_example_wrapper_and_updatedb_forbidden():
    tag = "FleetCarrierOwnerWelcome"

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
    tag = "FleetCarrierOwnerWelcome"
    findings = validate(
        family_text(
            tag,
            (
                "[<fccaptain>] Repeat this.",
                "[<fccaptain>] Repeat this.",
            ),
        ),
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
            TargetOverride("FleetCarrierOwnerWelcome", 1),
            TargetOverride("FleetCarrierOwnerReturn", 1),
        ],
    )
    text = "\n".join(
        [
            family_text(
                "FleetCarrierOwnerWelcome",
                ("[<fccaptain>] Same line.",),
            ),
            family_text(
                "FleetCarrierOwnerReturn",
                ("[<fccaptain>] Same line.",),
            ),
        ]
    )
    findings = validate(text, rules)
    assert by_code(findings, "duplicate") == []


def test_banned_word_and_canon_meta():
    tag = "FleetCarrierOwnerWelcome"

    findings = validate(
        family_text(tag, ("[<fccaptain>] This is frank.",)),
        single_tag_rules(tag, banned_words=["frank"]),
    )
    banned = by_code(findings, "banned_word")
    assert len(banned) == 1
    assert "frank" in banned[0].message
    assert "line 4" in banned[0].message

    # Whole-word only.
    findings = validate(
        family_text(tag, ("[<fccaptain>] Frankly, no.",)),
        single_tag_rules(tag, banned_words=["frank"]),
    )
    assert by_code(findings, "banned_word") == []

    # Tokens are stripped before the word scan.
    findings = validate(
        family_text(tag, ("[<fccaptain>] Use <cmdrname> now.",)),
        single_tag_rules(tag, banned_words=["cmdrname"]),
    )
    assert by_code(findings, "banned_word") == []

    # Canon meta-terms only when canon_as_reality is true.
    findings = validate(
        family_text(tag, ("[<fccaptain>] The player returns.",)),
        single_tag_rules(tag, canon_as_reality=True),
    )
    canon = by_code(findings, "canon_meta")
    assert len(canon) == 1
    assert "player" in canon[0].message
    assert canon[0].level == "error"

    findings = validate(
        family_text(tag, ("[<fccaptain>] The player returns.",)),
        single_tag_rules(tag, canon_as_reality=False),
    )
    assert by_code(findings, "canon_meta") == []


def test_ascii_rejects_non_ascii_content_line():
    tag = "FleetCarrierOwnerWelcome"
    text = family_text(tag, ("[<fccaptain>] Welcome \u2014 aboard.",))
    findings = validate(text, single_tag_rules(tag))
    ascii_findings = by_code(findings, "ascii")
    assert len(ascii_findings) == 1
    assert "line 4" in ascii_findings[0].message
    assert "@" + tag in ascii_findings[0].message
    assert "U+2014" in ascii_findings[0].message
    # The attribution comment line carries the robot emoji and is not content.
    assert len(ascii_findings) == 1


def test_ascii_catches_trailing_tab_and_nbsp():
    tag = "FleetCarrierOwnerWelcome"
    for suffix, code_point in (("\t", "U+0009"), ("\u00a0", "U+00A0")):
        text = family_text(
            tag,
            ("[<fccaptain>] Welcome aboard." + suffix,),
        )
        findings = validate(text, single_tag_rules(tag))
        ascii_findings = by_code(findings, "ascii")
        assert len(ascii_findings) == 1, repr(suffix)
        assert code_point in ascii_findings[0].message
        assert "line 4" in ascii_findings[0].message


# ---------------------------------------------------------------------------
# Live mode and master observations
# ---------------------------------------------------------------------------


def test_live_mode_reports_tag_conflict_for_foreign_owned_block():
    tag = "FleetCarrierOwnerWelcome"
    foreign = (
        "<!-- Prompted-By: Other\n"
        "<!-- Authored-By: 🤖 OpenCode (model#high) using other-skill@3.1.0\n"
        f"@{tag}\n"
        "[<fccaptain>] Foreign <notatoken>.\n"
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

    # An edcsc station-events attribution on an owned tag is also a conflict.
    edcsc = (
        "<!-- Prompted-By: Other\n"
        "<!-- Authored-By: 🤖 OpenCode (model#high) using "
        "edcopilot-space-station-chatter@3.1.0\n"
        f"@{tag}\n"
        "[<fccaptain>] Foreign <notatoken>.\n"
    )
    findings = validate(
        edcsc,
        base_rules(),
        master_present=True,
        live=True,
    )
    assert len(by_code(findings, "tag_conflict")) == 1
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
    duplicated = (
        family_text(tag, ("[<fccaptain>] First.",))
        + "\n"
        + family_text(tag, ("[<fccaptain>] Second.",))
    )
    findings = validate(
        duplicated,
        base_rules(),
        master_present=True,
        live=True,
    )
    assert len(by_code(findings, "tag_conflict")) == 1


def test_live_mode_validates_only_attributed_owned_blocks():
    tag = "FleetCarrierOwnerWelcome"
    prompted, authored = render_attribution(
        PROMPTED_BY, MODEL, THINKING, VERSION
    )
    text = (
        "<!-- user header\n"
        "@RandomShipName\n"
        "Unowned <weird> [example] \U0001f680\n"
        "\n"
        "<!-- Prompted-By: Other\n"
        "<!-- Authored-By: 🤖 OpenCode (model#high) using "
        "edcopilot-space-station-chatter@3.1.0\n"
        "@StationChatterDockingRequest\n"
        "[<stationname>] Station <alsounknown>.\n"
        "\n"
        "<!-- Prompted-By: Other\n"
        "<!-- Authored-By: 🤖 OpenCode (model#high) using "
        "edcopilot-system-content@3.1.0\n"
        "@SystemGreeting<~>Test System\n"
        "System <otherunknown>.\n"
        "\n"
        "<!-- user plain content\n"
        "No attribution at all.\n"
        "\n"
        f"{prompted}\n"
        f"{authored}\n"
        f"@{tag}\n"
        "[<fccaptain>] Use <notatoken>.\n"
        "\n"
        "<!-- Prompted-By: Other\n"
        "<!-- Authored-By: 🤖 OpenCode (model#high) using other-skill@3.1.0\n"
        "@FleetCarrierOwnerReturn\n"
        "Return <foreignunknown>.\n"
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
    assert "alsounknown" not in tokens[0].message
    # The unowned blocks are ignored (no ascii/example/token findings for
    # them). The foreign owned block is a conflict only.
    assert codes(findings) == ["tag_conflict", "token_unknown"]


def test_live_mode_does_not_require_missing_tags():
    tag = "FleetCarrierOwnerWelcome"
    text = family_text(tag, ("[<fccaptain>] Welcome to <stationname>.",))
    findings = validate(
        text,
        base_rules(),
        master_present=True,
        live=True,
    )
    assert by_code(findings, "count_tag") == []
    assert findings == []


def test_live_mode_does_not_require_rules_targets():
    tag = "FleetCarrierOwnerWelcome"
    text = family_text(tag, ("[<fccaptain>] Welcome to <stationname>.",))
    findings = validate(
        text,
        default_rules(),  # no target_total or overrides configured
        master_present=True,
        live=True,
    )
    assert by_code(findings, "rules") == []
    assert findings == []


def test_installed_services_restricts_owner_side_officer_tokens_and_voices():
    tag = "FleetCarrierOwnerGeneralChatter"
    rules = single_tag_rules(tag, installed_services=["fccaptain", "fcrefuel"])

    # Confirmed services pass as leading voice and inline token.
    findings = validate(
        family_text(
            tag,
            ("[<fcRefuel>] The <fcRefuel> depot is open.",),
        ),
        rules,
        master_present=True,
    )
    assert findings == []

    findings = validate(
        family_text(tag, ("[<fccaptain>] <fcCaptain> on deck.",)),
        rules,
        master_present=True,
    )
    assert findings == []

    # Uninstalled officer role fails as both voice and inline token, even when
    # master observations mention it.
    uninstalled = family_text(
        tag,
        ("[<fcRepair>] Visit <fcRepair> for repairs.",),
    )
    for master_kwargs in (
        {},
        {
            "master_tokens": {tag: {"fcrepair"}},
            "master_voices": {tag: {"fcrepair"}},
        },
    ):
        findings = validate(
            uninstalled,
            rules,
            master_present=True,
            **master_kwargs,
        )
        voice_unknown = by_code(findings, "voice_unknown")
        assert len(voice_unknown) == 1
        assert voice_unknown[0].level == "error"
        assert "fcRepair" in voice_unknown[0].message
        token_unknown = by_code(findings, "token_unknown")
        assert len(token_unknown) == 1
        assert token_unknown[0].level == "error"
        assert "fcRepair" in token_unknown[0].message

    # Visitor tags are unchanged by the restriction.
    visitor = "WelcomeFleetCarrierStandard"
    visitor_rules = single_tag_rules(
        visitor, installed_services=["fccaptain", "fcrefuel"]
    )
    assert (
        validate(
            family_text(visitor, ("[<fcOwnerCaptain>] Welcome aboard.",)),
            visitor_rules,
            master_present=True,
        )
        == []
    )

    # Empty installed_services leaves every service allowed.
    unrestricted_tag = "FleetCarrierOwnerWelcome"
    unrestricted_rules = single_tag_rules(
        unrestricted_tag, installed_services=[]
    )
    assert (
        validate(
            family_text(
                unrestricted_tag,
                ("[<fcRepair>] Visit <fcBartender> for a drink.",),
            ),
            unrestricted_rules,
            master_present=True,
        )
        == []
    )
    unrestricted_rules = single_tag_rules(unrestricted_tag)
    assert (
        validate(
            family_text(
                unrestricted_tag,
                ("[<fcBartender>] Visit <fcRepair> for repairs.",),
            ),
            unrestricted_rules,
            master_present=True,
        )
        == []
    )

    # Invalid items surface as a rules finding.
    invalid_rules = single_tag_rules(tag, installed_services=["bogus"])
    findings = validate(
        family_text(tag, ("[<fcRefuel>] Refuelling is available.",)),
        invalid_rules,
        master_present=True,
    )
    rule_findings = by_code(findings, "rules")
    assert len(rule_findings) == 1
    assert rule_findings[0].level == "error"
    assert "installed_services[0]" in rule_findings[0].message
    assert "bogus" in rule_findings[0].message


def test_master_observations_extend_allowed_tokens_and_voices():
    tag = "FleetCarrierOwnerDocked"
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
