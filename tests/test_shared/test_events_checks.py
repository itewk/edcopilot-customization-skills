from types import SimpleNamespace

from edcshared.events_checks import parse_events_file


class Finding:
    def __init__(self, level, code, message):
        self.level, self.code, self.message = level, code, message

    def __eq__(self, other):
        return (self.level, self.code, self.message) == (
            other.level,
            other.code,
            other.message,
        )


def test_parse_events_file_uses_supplied_registry_and_attribution_hook():
    spec = SimpleNamespace(
        owned_tags=("Alpha",),
        parse_attribution=lambda run: ("none", None),
        finding_cls=Finding,
    )
    result = parse_events_file("@Alpha\nHello\n", spec=spec)
    assert len(result.blocks) == 1
    block = result.blocks[0]
    assert (block.tag, block.known, block.attribution_state) == (
        "Alpha",
        True,
        "none",
    )
    assert [line for _, line in block.phrase_lines] == ["Hello"]
    assert [finding.code for finding in result.findings] == [
        "attribution_missing"
    ]
