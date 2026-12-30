"""Hermetic tests for the copilot-events filter and silence report.

The simulation is pure over parsed :class:`EventsBlock` values and the profile
rules: every test builds blocks directly (or through the parser for one
attribution smoke test) and pins exact row semantics, warning thresholds,
message formats and rendered report lines. No network, no real EDCoPilot
folders.
"""

from __future__ import annotations

import pytest

from edcpe.common.attribution import render_attribution
from edcpe.state.rules import (
    FilterQuota,
    TargetOverride,
    default_rules,
)
from edcpe.validate.checks import EventsBlock, parse_events_file
from edcpe.validate.filter_report import (
    SETTING_LABELS,
    SettingResult,
    filter_report_warnings,
    filter_usage,
    planned_filter_lines,
    render_filter_report,
    simulate_settings,
)

EXPECTED_LABELS = (
    "All Business ON",
    "All Business OFF",
    "Profanity ON",
    "Profanity OFF",
    "Dislikes Mining ON",
    "Dislikes Mining OFF",
    "Sweetheart Mode ON",
    "Sweetheart Mode OFF",
    "Innuendo ON",
    "Innuendo OFF",
    "Alcohol Free OFF",
    "Alcohol Free ON",
    "Vegan OFF",
    "Vegan ON",
    "Tough Love ON",
    "Tough Love OFF",
    "Crime attitude Neutral",
    "Crime attitude Dislikes",
    "Crime attitude Likes",
    "Commander gender Male",
    "Commander gender Female",
    "Commander gender Non-specific",
    "AI gender Male",
    "AI gender Female",
    "AI gender Non-specific",
    "Xeno stance Anti",
    "Xeno stance Peace",
    "Xeno stance Pro",
    "Home system In home system",
    "Home system Not in home system",
)


def make_block(
    tag: str, lines: list[str], *, tag_line: int = 1
) -> EventsBlock:
    """A known, validly attributed block carrying ``lines``."""
    return EventsBlock(
        tag=tag,
        tag_line=tag_line,
        known=True,
        attribution_state="valid",
        attribution=None,
        content_lines=[
            (index + 1, line) for index, line in enumerate(lines)
        ],
    )


def by_label(blocks, rules=None):
    """Simulate and index the results by row label."""
    results = simulate_settings(blocks, rules or default_rules())
    return {result.label: result for result in results}


def rules_with(*, filters=(), targets=(), target_total=0):
    """Rules with the given filters and owned-tag targets."""
    rules = default_rules()
    rules.target_total = target_total
    rules.target_overrides = [
        TargetOverride(pattern=tag, count=count) for tag, count in targets
    ]
    rules.filters = list(filters)
    return rules


# ---------------------------------------------------------------------------
# Row labels and SettingResult
# ---------------------------------------------------------------------------


def test_setting_labels_pin_order_and_count():
    assert SETTING_LABELS == EXPECTED_LABELS
    assert len(SETTING_LABELS) == 30


def test_setting_result_percent_and_fraction():
    result = SettingResult("X", 1, 3, ("Tag",))
    assert result.percent == 33
    assert result.percent_frac == pytest.approx(1 / 3)
    empty = SettingResult("X", 0, 0, ())
    assert empty.percent == 0
    assert empty.percent_frac == 0.0


# ---------------------------------------------------------------------------
# All Business dimension (special complement rule)
# ---------------------------------------------------------------------------


def test_all_business_on_and_off_are_complementary_and_silence():
    blocks = [
        make_block("WithBusiness", ["(allbusiness)Hello"]),
        make_block("WithoutBusiness", ["Plain line"]),
    ]
    results = by_label(blocks)

    on = results["All Business ON"]
    assert (on.eligible, on.total) == (1, 2)
    assert on.silenced_tags == ("WithoutBusiness",)

    off = results["All Business OFF"]
    assert (off.eligible, off.total) == (1, 2)
    assert off.silenced_tags == ("WithBusiness",)

    # Other dimensions treat allbusiness as favourable.
    assert results["Profanity ON"].eligible == 2
    assert results["Profanity OFF"].eligible == 2


def test_a_tag_with_both_kinds_is_not_silenced_in_either_business_state():
    blocks = [
        make_block("WithBusiness", ["(allbusiness)Hello"]),
        make_block("WithoutBusiness", ["Plain line"]),
        make_block("Mixed", ["(allbusiness)One", "Two"]),
    ]
    results = by_label(blocks)

    on = results["All Business ON"]
    assert on.eligible == 2
    assert on.silenced_tags == ("WithoutBusiness",)

    off = results["All Business OFF"]
    assert off.eligible == 2
    assert off.silenced_tags == ("WithBusiness",)


def test_all_business_ignores_other_dimensions():
    blocks = [make_block("Alpha", ["(allbusiness)(profanity)Bad"])]
    results = by_label(blocks)
    assert results["All Business ON"].eligible == 1
    assert results["All Business OFF"].eligible == 0
    assert results["Profanity OFF"].eligible == 0


# ---------------------------------------------------------------------------
# Boolean dimensions
# ---------------------------------------------------------------------------


def test_profanity_on_permits_every_line_off_excludes_profanity():
    blocks = [
        make_block("Alpha", ["Plain", "(profanity)Bad"]),
        make_block("Beta", ["(profanity)(innuendo)Double"]),
    ]
    results = by_label(blocks)

    assert results["Profanity ON"].eligible == 3
    assert results["Profanity ON"].silenced_tags == ()
    assert results["Profanity OFF"].eligible == 1
    assert results["Profanity OFF"].silenced_tags == ("Beta",)
    # Innuendo is an independent dimension.
    assert results["Innuendo OFF"].eligible == 2
    assert results["Innuendo OFF"].silenced_tags == ("Beta",)


@pytest.mark.parametrize(
    "on_label,off_label,filter_name",
    [
        ("Profanity ON", "Profanity OFF", "profanity"),
        ("Dislikes Mining ON", "Dislikes Mining OFF", "dislikesmining"),
        ("Sweetheart Mode ON", "Sweetheart Mode OFF", "flirt"),
        ("Innuendo ON", "Innuendo OFF", "innuendo"),
        ("Alcohol Free OFF", "Alcohol Free ON", "alcohol"),
        ("Vegan OFF", "Vegan ON", "vegan"),
        ("Tough Love ON", "Tough Love OFF", "toughlove"),
    ],
)
def test_boolean_dimension_states(on_label, off_label, filter_name):
    blocks = [
        make_block("Plain", ["Plain line"]),
        make_block("Filtered", [f"({filter_name})Gated line"]),
    ]
    results = by_label(blocks)

    permissive = results[on_label]
    assert (permissive.eligible, permissive.total) == (2, 2)
    assert permissive.silenced_tags == ()

    restrictive = results[off_label]
    assert (restrictive.eligible, restrictive.total) == (1, 2)
    assert restrictive.silenced_tags == ("Filtered",)


def test_alcohol_free_on_excludes_alcohol_and_off_counts_all():
    blocks = [
        make_block("Alpha", ["Plain", "(alcohol)Drunk"]),
    ]
    results = by_label(blocks)
    assert results["Alcohol Free OFF"].eligible == 2
    assert results["Alcohol Free ON"].eligible == 1
    # The mixed tag still has the plain line, so it is not silenced.
    assert results["Alcohol Free ON"].silenced_tags == ()


# ---------------------------------------------------------------------------
# Enumerated dimensions
# ---------------------------------------------------------------------------


def test_crime_attitude_states():
    blocks = [
        make_block(
            "Crime",
            [
                "(crime_neutral)Neutral",
                "(crime_dislike)Dislike",
                "(crime_like)Like",
                "Unfiltered",
            ],
        )
    ]
    results = by_label(blocks)
    assert results["Crime attitude Neutral"].eligible == 2
    assert results["Crime attitude Dislikes"].eligible == 2
    assert results["Crime attitude Likes"].eligible == 2
    assert all(
        results[label].silenced_tags == ()
        for label in (
            "Crime attitude Neutral",
            "Crime attitude Dislikes",
            "Crime attitude Likes",
        )
    )


def test_crime_tag_with_only_other_crime_state_is_silenced():
    blocks = [
        make_block("NeutralTag", ["(crime_neutral)Neutral"]),
        make_block("LikeTag", ["(crime_like)Like"]),
    ]
    results = by_label(blocks)
    neutral = results["Crime attitude Neutral"]
    assert neutral.eligible == 1
    assert neutral.silenced_tags == ("LikeTag",)
    likes = results["Crime attitude Likes"]
    assert likes.eligible == 1
    assert likes.silenced_tags == ("NeutralTag",)
    dislikes = results["Crime attitude Dislikes"]
    assert dislikes.eligible == 0
    assert dislikes.silenced_tags == ("LikeTag", "NeutralTag")


def test_commander_gender_states():
    blocks = [
        make_block(
            "Gender",
            [
                "(CMDRisMale)Sir",
                "(CMDRisFemale)Ma'am",
                "Commander",
            ],
        )
    ]
    results = by_label(blocks)
    assert results["Commander gender Male"].eligible == 2
    assert results["Commander gender Female"].eligible == 2
    assert results["Commander gender Non-specific"].eligible == 1


def test_commander_gender_both_filters_matches_no_state():
    blocks = [
        make_block("Both", ["(CMDRisMale)(CMDRisFemale)Both"]),
        make_block("Neutral", ["(allbusiness)Neutral"]),
    ]
    results = by_label(blocks)
    assert results["Commander gender Male"].eligible == 1
    assert results["Commander gender Female"].eligible == 1
    assert results["Commander gender Non-specific"].eligible == 1
    assert results["Commander gender Male"].silenced_tags == ("Both",)
    assert results["Commander gender Non-specific"].silenced_tags == ("Both",)


def test_ai_gender_states():
    blocks = [
        make_block(
            "Gender",
            [
                "(AIisMale)Sir",
                "(AIisFemale)Ma'am",
                "Neutral",
            ],
        )
    ]
    results = by_label(blocks)
    assert results["AI gender Male"].eligible == 2
    assert results["AI gender Female"].eligible == 2
    assert results["AI gender Non-specific"].eligible == 1


def test_ai_gender_non_specific_excludes_ai_gender_filters():
    blocks = [
        make_block("Male", ["(AIisMale)Sir"]),
        make_block("Plain", ["Neutral"]),
    ]
    results = by_label(blocks)
    assert results["AI gender Non-specific"].eligible == 1
    assert results["AI gender Non-specific"].silenced_tags == ("Male",)


def test_xeno_stance_states():
    blocks = [
        make_block(
            "Xeno",
            [
                "(XenoStance_Anti)Anti",
                "(XenoStance_Peace)Peace",
                "(XenoStance_Pro)Pro",
                "Unfiltered",
            ],
        )
    ]
    results = by_label(blocks)
    assert results["Xeno stance Anti"].eligible == 2
    assert results["Xeno stance Peace"].eligible == 2
    assert results["Xeno stance Pro"].eligible == 2


def test_home_system_states():
    blocks = [
        make_block(
            "Home",
            [
                "(homesystem)Home",
                "(nothomesystem)Away",
                "Unfiltered",
            ],
        )
    ]
    results = by_label(blocks)
    assert results["Home system In home system"].eligible == 2
    assert results["Home system Not in home system"].eligible == 2


def test_home_system_mismatched_tag_is_silenced():
    blocks = [
        make_block("HomeOnly", ["(homesystem)Home"]),
        make_block("AwayOnly", ["(nothomesystem)Away"]),
    ]
    results = by_label(blocks)
    assert results["Home system In home system"].eligible == 1
    assert results["Home system In home system"].silenced_tags == ("AwayOnly",)
    assert results["Home system Not in home system"].eligible == 1
    assert (
        results["Home system Not in home system"].silenced_tags
        == ("HomeOnly",)
    )


# ---------------------------------------------------------------------------
# notranslate
# ---------------------------------------------------------------------------


def test_notranslate_belongs_to_no_dimension():
    plain = [make_block("Alpha", ["Hello"])]
    translated = [make_block("Alpha", ["(notranslate)Hello"])]
    plain_results = by_label(plain)
    translated_results = by_label(translated)
    assert translated_results == plain_results
    # It behaves like an unfiltered line in every row: only All Business ON
    # (the complement rule) does not include it.
    for label in SETTING_LABELS:
        expected = 0 if label == "All Business ON" else 1
        assert translated_results[label].eligible == expected


def test_notranslate_alongside_other_filters_does_not_change_eligibility():
    blocks = [
        make_block("Alpha", ["(profanity)(notranslate)Bad"]),
    ]
    results = by_label(blocks)
    assert results["Profanity ON"].eligible == 1
    assert results["Profanity OFF"].eligible == 0


# ---------------------------------------------------------------------------
# silenced_tags and empty input
# ---------------------------------------------------------------------------


def test_silenced_tags_are_sorted_without_at_sign():
    blocks = [
        make_block("Zeta", ["(profanity)Bad"]),
        make_block("Alpha", ["(profanity)Also bad"]),
    ]
    results = by_label(blocks)
    assert results["Profanity OFF"].silenced_tags == ("Alpha", "Zeta")


def test_empty_blocks_have_zero_total_and_no_warnings():
    results = simulate_settings([], default_rules())
    assert len(results) == 30
    assert all(result.total == 0 for result in results)
    assert all(result.eligible == 0 for result in results)
    assert all(result.silenced_tags == () for result in results)
    assert filter_report_warnings(results, 0) == []


def test_tag_with_no_phrase_lines_is_never_silenced():
    blocks = [make_block("Empty", ["REPLACE"])]
    results = by_label(blocks)
    assert all(result.total == 0 for result in results.values())
    assert all(result.silenced_tags == () for result in results.values())


# ---------------------------------------------------------------------------
# Warnings
# ---------------------------------------------------------------------------


def test_warning_at_zero_percent():
    results = [SettingResult("All Business ON", 0, 10, ())]
    assert filter_report_warnings(results, 10) == [
        "setting All Business ON leaves 0/10 line(s) (0%)"
    ]


def test_warning_below_five_percent_four_percent():
    results = [SettingResult("Profanity OFF", 1, 26, ())]
    assert filter_report_warnings(results, 26) == [
        "setting Profanity OFF leaves 1/26 line(s) (3%)"
    ]


def test_no_warning_at_exactly_five_percent():
    results = [SettingResult("Profanity OFF", 1, 20, ())]
    assert filter_report_warnings(results, 20) == []


def test_silenced_tag_warns_even_when_overall_share_is_healthy():
    results = [SettingResult("Profanity OFF", 19, 20, ("Tag",))]
    assert filter_report_warnings(results, 20) == [
        "setting Profanity OFF leaves 19/20 line(s) (95%) and silences "
        "1 tag(s): @Tag"
    ]


def test_warning_lists_multiple_silenced_tags():
    results = [SettingResult("X", 0, 2, ("Alpha", "Beta"))]
    assert filter_report_warnings(results, 2) == [
        "setting X leaves 0/2 line(s) (0%) and silences 2 tag(s): @Alpha, "
        "@Beta"
    ]


def test_warnings_empty_when_total_zero_even_with_results():
    results = [SettingResult("X", 0, 0, ("Tag",))]
    assert filter_report_warnings(results, 0) == []


def test_one_warning_per_offending_result_in_order():
    results = [
        SettingResult("Good", 20, 20, ()),
        SettingResult("Bad", 1, 26, ()),
        SettingResult("Silent", 20, 26, ("Tag",)),
    ]
    assert filter_report_warnings(results, 26) == [
        "setting Bad leaves 1/26 line(s) (3%)",
        "setting Silent leaves 20/26 line(s) (76%) and silences 1 tag(s): "
        "@Tag",
    ]


# ---------------------------------------------------------------------------
# filter_usage and planned_filter_lines
# ---------------------------------------------------------------------------


def test_filter_usage_counts_once_per_filter_per_line():
    blocks = [
        make_block(
            "Alpha",
            [
                "(profanity)One",
                "(profanity)(profanity)Two",
                "(profanity)(innuendo)Three",
                "(notknownfilter)Four",
                "(notranslate)Five",
                "Plain",
                "REPLACE",
            ],
        )
    ]
    assert filter_usage(blocks) == {
        "innuendo": 1,
        "notranslate": 1,
        "profanity": 3,
    }


def test_filter_usage_is_canonical_for_case_variants():
    blocks = [make_block("Alpha", ["(PROFANITY)Bad"])]
    assert filter_usage(blocks) == {"profanity": 1}


def test_planned_filter_lines_count_and_percent_floor():
    rules = rules_with(
        filters=[
            FilterQuota(name="profanity", count=3),
            FilterQuota(name="innuendo", percent=12),
        ],
        targets=[
            ("FSSEarthlikeWorldDiscovered", 10),
            ("MiningFoundCores", 10),
        ],
    )
    # phrase_total = 20; 12% of 20 = 2.4 -> floor 2.
    assert planned_filter_lines(rules) == {"profanity": 3, "innuendo": 2}


def test_planned_filter_lines_empty_without_filters():
    rules = rules_with(targets=[("FSSEarthlikeWorldDiscovered", 5)])
    assert planned_filter_lines(rules) == {}


# ---------------------------------------------------------------------------
# render_filter_report
# ---------------------------------------------------------------------------


RENDER_RULES = rules_with(
    filters=[
        FilterQuota(name="innuendo", count=1),
        FilterQuota(name="profanity", count=1),
    ],
    targets=[("Alpha", 1), ("Beta", 1)],
)

RENDER_BLOCKS = [
    make_block("Alpha", ["(profanity)Bad"]),
    make_block("Beta", ["(innuendo)Flirt"]),
]


def test_render_filter_report_exact_lines():
    lines = render_filter_report(
        "test-profile", "Test Profile", RENDER_RULES, RENDER_BLOCKS
    )
    expected = [
        "edcpe: filter report: profile test-profile - Test Profile",
        "edcpe: lines: 2 across 2 tag(s)",
        "edcpe: filter (innuendo): 1 line(s), planned 1",
        "edcpe: filter (profanity): 1 line(s), planned 1",
        "edcpe: setting All Business ON: 0/2 line(s) (0%) - WARNING",
        "edcpe: setting All Business OFF: 2/2 line(s) (100%) - ok",
        "edcpe: setting Profanity ON: 2/2 line(s) (100%) - ok",
        "edcpe: setting Profanity OFF: 1/2 line(s) (50%) - WARNING",
        "edcpe: setting Dislikes Mining ON: 2/2 line(s) (100%) - ok",
        "edcpe: setting Dislikes Mining OFF: 2/2 line(s) (100%) - ok",
        "edcpe: setting Sweetheart Mode ON: 2/2 line(s) (100%) - ok",
        "edcpe: setting Sweetheart Mode OFF: 2/2 line(s) (100%) - ok",
        "edcpe: setting Innuendo ON: 2/2 line(s) (100%) - ok",
        "edcpe: setting Innuendo OFF: 1/2 line(s) (50%) - WARNING",
        "edcpe: setting Alcohol Free OFF: 2/2 line(s) (100%) - ok",
        "edcpe: setting Alcohol Free ON: 2/2 line(s) (100%) - ok",
        "edcpe: setting Vegan OFF: 2/2 line(s) (100%) - ok",
        "edcpe: setting Vegan ON: 2/2 line(s) (100%) - ok",
        "edcpe: setting Tough Love ON: 2/2 line(s) (100%) - ok",
        "edcpe: setting Tough Love OFF: 2/2 line(s) (100%) - ok",
        "edcpe: setting Crime attitude Neutral: 2/2 line(s) (100%) - ok",
        "edcpe: setting Crime attitude Dislikes: 2/2 line(s) (100%) - ok",
        "edcpe: setting Crime attitude Likes: 2/2 line(s) (100%) - ok",
        "edcpe: setting Commander gender Male: 2/2 line(s) (100%) - ok",
        "edcpe: setting Commander gender Female: 2/2 line(s) (100%) - ok",
        "edcpe: setting Commander gender Non-specific: 2/2 line(s) "
        "(100%) - ok",
        "edcpe: setting AI gender Male: 2/2 line(s) (100%) - ok",
        "edcpe: setting AI gender Female: 2/2 line(s) (100%) - ok",
        "edcpe: setting AI gender Non-specific: 2/2 line(s) (100%) - ok",
        "edcpe: setting Xeno stance Anti: 2/2 line(s) (100%) - ok",
        "edcpe: setting Xeno stance Peace: 2/2 line(s) (100%) - ok",
        "edcpe: setting Xeno stance Pro: 2/2 line(s) (100%) - ok",
        "edcpe: setting Home system In home system: 2/2 line(s) (100%) - ok",
        "edcpe: setting Home system Not in home system: 2/2 line(s) "
        "(100%) - ok",
        "edcpe: warning: setting All Business ON leaves 0/2 line(s) (0%) "
        "and silences 2 tag(s): @Alpha, @Beta",
        "edcpe: warning: setting Profanity OFF leaves 1/2 line(s) (50%) "
        "and silences 1 tag(s): @Alpha",
        "edcpe: warning: setting Innuendo OFF leaves 1/2 line(s) (50%) "
        "and silences 1 tag(s): @Beta",
    ]
    assert lines == expected
    assert len(lines) == 2 + 2 + 30 + 3


def test_render_filter_report_only_tag_header_variant():
    lines = render_filter_report(
        "test-profile",
        "Test Profile",
        RENDER_RULES,
        [RENDER_BLOCKS[1]],
        only_tag="Beta",
    )
    assert lines[0] == (
        "edcpe: filter report: profile test-profile - Test Profile "
        "(tag @Beta)"
    )
    assert lines[1] == "edcpe: lines: 1 across 1 tag(s)"


def test_render_filter_report_no_warnings_line():
    rules = rules_with(
        filters=[FilterQuota(name="allbusiness", count=1)],
        targets=[("FSSEarthlikeWorldDiscovered", 2)],
    )
    blocks = [make_block("Alpha", ["(allbusiness)Hi", "Plain"])]
    lines = render_filter_report(
        "test-profile", "Test Profile", rules, blocks
    )
    assert lines[0] == (
        "edcpe: filter report: profile test-profile - Test Profile"
    )
    assert lines[1] == "edcpe: lines: 2 across 1 tag(s)"
    assert lines[2] == "edcpe: filter (allbusiness): 1 line(s), planned 1"
    assert lines[-1] == (
        "edcpe: no silence warnings: every setting state leaves at least 5% "
        "of lines eligible and at least one line in every tag with content"
    )
    assert not any(line.startswith("edcpe: warning:") for line in lines)
    setting_lines = [
        line for line in lines if line.startswith("edcpe: setting ")
    ]
    assert setting_lines
    assert all(line.endswith(" - ok") for line in setting_lines)


def test_render_filter_report_filter_usage_none():
    rules = rules_with()
    blocks = [make_block("Alpha", ["Plain"])]
    lines = render_filter_report(
        "test-profile", "Test Profile", rules, blocks
    )
    assert lines[2] == "edcpe: filter usage: none"


def test_render_filter_report_unplanned_extra_filters_sorted():
    rules = rules_with()
    blocks = [
        make_block(
            "Alpha",
            ["(profanity)Bad", "(innuendo)Flirt", "(alcohol)Drink"],
        )
    ]
    lines = render_filter_report(
        "test-profile", "Test Profile", rules, blocks
    )
    filter_lines = [line for line in lines if "filter (" in line]
    assert filter_lines == [
        "edcpe: filter (alcohol): 1 line(s), unplanned",
        "edcpe: filter (innuendo): 1 line(s), unplanned",
        "edcpe: filter (profanity): 1 line(s), unplanned",
    ]


def test_render_filter_report_planned_plus_unplanned_mix():
    rules = rules_with(
        filters=[FilterQuota(name="profanity", count=1)],
        targets=[("Alpha", 1)],
    )
    blocks = [make_block("Alpha", ["(innuendo)Flirt"])]
    lines = render_filter_report(
        "test-profile", "Test Profile", rules, blocks
    )
    filter_lines = [line for line in lines if "filter (" in line]
    assert filter_lines == [
        "edcpe: filter (profanity): 0 line(s), planned 1",
        "edcpe: filter (innuendo): 1 line(s), unplanned",
    ]


def test_parsed_attributed_family_feeds_the_report():
    attribution = "\n".join(
        render_attribution(
            "CMDR Example", "opencode/deepseek", "high", "3.2.0"
        )
    )
    text = (
        attribution + "\n"
        "@Alpha\n"
        "(allbusiness)Hello\n"
        "Plain line\n"
    )
    parsed = parse_events_file(text)
    assert [block.tag for block in parsed.blocks] == ["Alpha"]
    assert parsed.blocks[0].attribution_state == "valid"

    results = simulate_settings(parsed.blocks, default_rules())
    found = {result.label: result for result in results}
    assert found["All Business ON"].eligible == 1
    assert found["All Business OFF"].eligible == 1
    assert found["All Business ON"].silenced_tags == ()
