from types import SimpleNamespace

from edcshared.events_writer import render_family, validate_payload


def _spec(**overrides):
    base = dict(
        owned_tags=frozenset({"Alpha"}), require_nonempty_blocks=False,
        validate_owned_tags_in_payload=False, duplicate_fix="one",
        tag_kind="test tags", owned_tag_count=None,
        render_attribution=lambda a, b, c, d: ("P", "A"),
    )
    base.update(overrides)
    return SimpleNamespace(**base)


def test_render_family_uses_the_supplied_attribution():
    text = render_family(
        [{"tag": "Alpha", "lines": ["Hi"], "provenance": {"prompted_by": "C", "model": "m", "thinking_level": "h"}}],
        replace_shipped=False, version="1.0", newline="\n", spec=_spec(),
    )
    assert text == "P\nA\n@Alpha\nHi\n"


def test_validate_payload_empty_blocks_follows_the_flag():
    assert validate_payload({"blocks": []}, spec=_spec(require_nonempty_blocks=False)) == []
    assert validate_payload({"blocks": []}, spec=_spec(require_nonempty_blocks=True)) != []


def test_validate_payload_duplicate_scope_follows_the_owned_tag_flag():
    payload = {
        "blocks": [
            {"tag": "Alpha", "lines": ["Hi"]},
            {"tag": "Beta", "lines": ["Hi"]},
            {"tag": "Beta", "lines": ["Hi"]},
        ],
        "provenance": {"model": "m", "thinking_level": "h"},
    }
    # Without owned-tag validation, every non-empty tag is duplicate-checked.
    errors = validate_payload(payload, spec=_spec(duplicate_fix="one"))
    assert ('"blocks[2]" duplicates tag \'Beta\' (first seen at blocks[1])', "one") in errors
    # With owned-tag validation, only owned tags are duplicate-checked.
    errors = validate_payload(
        payload,
        spec=_spec(validate_owned_tags_in_payload=True, owned_tags=frozenset({"Alpha"})),
    )
    assert not any("duplicates tag" in message for message, _ in errors)
