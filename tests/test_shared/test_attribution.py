from edcshared.attribution import Attribution, marker_field, parse_attribution, render_attribution

SKILL = "edcopilot-test-skill"

def test_render_and_parse_round_trip():
    prompted, authored = render_attribution("CMDR Jane", "provider/model", "high", "4.0.1", skill=SKILL)
    assert prompted == "<!-- Prompted-By: CMDR Jane"
    assert authored == f"<!-- Authored-By: 🤖 OpenCode (provider/model#high) using {SKILL}@4.0.1"
    state, parsed = parse_attribution([prompted, authored], skill=SKILL)
    assert state == "valid"
    assert parsed == Attribution("CMDR Jane", "provider/model", "high", SKILL, "4.0.1")

def test_parse_wrong_skill_is_invalid_and_absent_is_none():
    prompted, authored = render_attribution("C", "m", "high", "4.0.1", skill="other-skill")
    assert parse_attribution([prompted, authored], skill=SKILL) == ("invalid", None)
    assert parse_attribution(["<!-- plain comment -->"], skill=SKILL) == ("none", None)

def test_marker_field_normalizes_and_model_hash_round_trips():
    assert marker_field(None) == "unknown"
    assert marker_field("   ") == "unknown"
    assert marker_field("a\r\nb") == "a  b"
    prompted, authored = render_attribution("C", "model#v2", "max", "4.0.1", skill=SKILL)
    state, parsed = parse_attribution([prompted, authored], skill=SKILL)
    assert (state, parsed.model, parsed.thinking_level) == ("valid", "model#v2", "max")
