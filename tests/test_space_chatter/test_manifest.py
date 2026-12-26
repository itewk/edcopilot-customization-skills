"""Hermetic tests for the space-chatter manifest state file.

The manifest maps each conversation block to a theme, a sha256 fingerprint of
its rendered speaker lines and its provenance record. Every filesystem test
uses ``tmp_path``; the corrupt cases pin that a :class:`ManifestError` names
the offending path so the CLI can print a diagnosis instead of a traceback.
"""

from __future__ import annotations

import hashlib
import json

import pytest
from edcsc.state.manifest import (
    MANIFEST_VERSION,
    Manifest,
    ManifestBlock,
    ManifestError,
    block_fingerprint,
    load_manifest,
    save_manifest,
)

# sha256 of b"[<ship1>] hi\n[<stationname>] o7" (UTF-8, no trailing newline).
EXPECTED_FINGERPRINT = (
    "4bda85cfe61a3815d03feaafe8ef0900d9418417235203632cb0691d7257193c"
)
EMPTY_FINGERPRINT = (
    "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
)


# ---------------------------------------------------------------------------
# Constants and fingerprints
# ---------------------------------------------------------------------------


def test_manifest_version_and_error_type():
    assert MANIFEST_VERSION == 1
    assert issubclass(ManifestError, Exception)


def test_block_fingerprint_exact_value():
    lines = ["[<ship1>] hi", "[<stationname>] o7"]

    assert block_fingerprint(lines) == EXPECTED_FINGERPRINT
    assert block_fingerprint(lines) == hashlib.sha256(
        "\n".join(lines).encode("utf-8")
    ).hexdigest()
    assert len(block_fingerprint(lines)) == 64


def test_block_fingerprint_strips_surrounding_whitespace_per_line():
    assert (
        block_fingerprint(["   [<ship1>] hi\t", " [<stationname>] o7   "])
        == EXPECTED_FINGERPRINT
    )


def test_block_fingerprint_empty_list_is_sha256_of_empty_bytes():
    assert block_fingerprint([]) == EMPTY_FINGERPRINT


# ---------------------------------------------------------------------------
# Manifest values
# ---------------------------------------------------------------------------


def test_manifest_to_dict_key_order_and_defaults():
    fingerprint = "0" * 64
    manifest = Manifest(blocks=[ManifestBlock("traffic-control", fingerprint)])

    assert manifest.version == 1
    data = manifest.to_dict()
    assert data == {
        "version": 1,
        "blocks": [
            {
                "theme": "traffic-control",
                "fingerprint": fingerprint,
                "provenance": None,
            }
        ],
    }
    assert list(data) == ["version", "blocks"]
    assert list(data["blocks"][0]) == ["theme", "fingerprint", "provenance"]


def test_manifest_to_dict_provenance_key_order_is_canonical():
    provenance = {
        "thinking_level": "high",
        "model": "opencode/deepseek-v4.1-flash#high",
        "prompted_by": "CMDR Example",
    }
    manifest = Manifest(
        blocks=[
            ManifestBlock(
                "traffic-control",
                "0" * 64,
                provenance=dict(provenance),
            )
        ]
    )

    data = manifest.to_dict()

    assert data["blocks"][0]["provenance"] == {
        "prompted_by": "CMDR Example",
        "model": "opencode/deepseek-v4.1-flash#high",
        "thinking_level": "high",
    }
    assert list(data["blocks"][0]["provenance"]) == [
        "prompted_by",
        "model",
        "thinking_level",
    ]


def test_manifest_block_provenance_defaults_to_none():
    block = ManifestBlock("traffic-control", "0" * 64)

    assert block.theme == "traffic-control"
    assert block.fingerprint == "0" * 64
    assert block.provenance is None


def test_manifest_to_dict_carries_explicit_version():
    data = Manifest(blocks=[], version=3).to_dict()

    assert data == {"version": 3, "blocks": []}
    assert list(data) == ["version", "blocks"]


# ---------------------------------------------------------------------------
# save_manifest / load_manifest
# ---------------------------------------------------------------------------


PROVENANCE = {
    "prompted_by": "CMDR Example",
    "model": "opencode/deepseek-v4.1-flash#high",
    "thinking_level": "high",
}


def test_save_then_load_roundtrip(tmp_path):
    path = tmp_path / "context" / "space-chatter" / "manifest.json"
    manifest = Manifest(
        blocks=[
            ManifestBlock(
                "traffic-control",
                EXPECTED_FINGERPRINT,
                provenance=dict(PROVENANCE),
            ),
            ManifestBlock("local-lore", EMPTY_FINGERPRINT),
        ]
    )

    save_manifest(path, manifest)
    loaded = load_manifest(path)

    assert loaded is not None
    assert loaded.version == 1
    assert loaded.blocks == [
        ManifestBlock(
            "traffic-control",
            EXPECTED_FINGERPRINT,
            provenance=dict(PROVENANCE),
        ),
        ManifestBlock("local-lore", EMPTY_FINGERPRINT),
    ]
    assert loaded == manifest
    assert loaded.blocks[0].provenance == PROVENANCE
    assert list(loaded.blocks[0].provenance) == [
        "prompted_by",
        "model",
        "thinking_level",
    ]
    assert loaded.blocks[1].provenance is None


def test_saved_bytes_key_order_lf_no_bom_trailing_newline(tmp_path):
    path = tmp_path / "manifest.json"
    manifest = Manifest(
        blocks=[
            ManifestBlock(
                "traffic-control",
                EXPECTED_FINGERPRINT,
                provenance=dict(PROVENANCE),
            ),
            ManifestBlock("local-lore", EMPTY_FINGERPRINT),
        ]
    )

    save_manifest(path, manifest)

    expected = (
        "{\n"
        '  "version": 1,\n'
        '  "blocks": [\n'
        "    {\n"
        '      "theme": "traffic-control",\n'
        f'      "fingerprint": "{EXPECTED_FINGERPRINT}",\n'
        '      "provenance": {\n'
        '        "prompted_by": "CMDR Example",\n'
        '        "model": "opencode/deepseek-v4.1-flash#high",\n'
        '        "thinking_level": "high"\n'
        "      }\n"
        "    },\n"
        "    {\n"
        '      "theme": "local-lore",\n'
        f'      "fingerprint": "{EMPTY_FINGERPRINT}",\n'
        '      "provenance": null\n'
        "    }\n"
        "  ]\n"
        "}\n"
    )
    raw = path.read_bytes()
    assert raw == expected.encode("utf-8")
    assert not raw.startswith(b"\xef\xbb\xbf")
    assert b"\r" not in raw
    assert raw.endswith(b"\n")
    assert not raw.endswith(b"\n\n")


def test_saved_empty_manifest_bytes(tmp_path):
    path = tmp_path / "manifest.json"

    save_manifest(path, Manifest(blocks=[]))

    assert path.read_bytes() == b'{\n  "version": 1,\n  "blocks": []\n}\n'


def test_save_overwrites_existing_file_and_is_utf8(tmp_path):
    path = tmp_path / "manifest.json"
    path.write_text("not json at all", encoding="utf-8")
    manifest = Manifest(
        blocks=[
            ManifestBlock(
                "thème-étoile",
                "a" * 64,
                provenance={
                    "prompted_by": "CMDR Étoile",
                    "model": "modèle",
                    "thinking_level": "high",
                },
            )
        ]
    )

    save_manifest(path, manifest)

    loaded = load_manifest(path)
    assert loaded is not None
    assert loaded.blocks == manifest.blocks
    text = path.read_text(encoding="utf-8")
    assert '"thème-étoile"' in text
    assert "\\u" not in text


def test_load_missing_file_returns_none(tmp_path):
    assert load_manifest(tmp_path / "missing.json") is None


def test_load_unreadable_directory_raises_manifest_error_naming_path(tmp_path):
    directory = tmp_path / "manifest-is-a-directory"
    directory.mkdir()

    with pytest.raises(ManifestError) as excinfo:
        load_manifest(directory)

    assert str(directory) in str(excinfo.value)


def test_load_tolerates_bom(tmp_path):
    path = tmp_path / "manifest.json"
    content = json.dumps(
        {
            "version": 1,
            "blocks": [{"theme": "t", "fingerprint": "a" * 64}],
        }
    )
    path.write_bytes(b"\xef\xbb\xbf" + content.encode("utf-8"))

    loaded = load_manifest(path)

    assert loaded == Manifest(blocks=[ManifestBlock("t", "a" * 64)])


def test_load_ignores_unknown_keys_at_top_level_and_in_blocks(tmp_path):
    path = tmp_path / "manifest.json"
    path.write_text(
        json.dumps(
            {
                "version": 1,
                "generated_at": "2026-12-25",
                "blocks": [
                    {
                        "theme": "traffic-control",
                        "fingerprint": "a" * 64,
                        "note": "extra",
                    }
                ],
                "extra": {"nested": True},
            }
        ),
        encoding="utf-8",
    )

    loaded = load_manifest(path)

    assert loaded is not None
    assert loaded.blocks == [ManifestBlock("traffic-control", "a" * 64)]
    assert loaded.blocks[0].provenance is None

    # A save after loading drops the unknown keys.
    out = tmp_path / "out.json"
    save_manifest(out, loaded)
    data = json.loads(out.read_text(encoding="utf-8"))
    assert list(data) == ["version", "blocks"]
    assert list(data["blocks"][0]) == ["theme", "fingerprint", "provenance"]


def test_load_legacy_entry_without_provenance_key_loads_as_none(tmp_path):
    path = tmp_path / "manifest.json"
    path.write_text(
        json.dumps(
            {
                "version": 1,
                "blocks": [{"theme": "t", "fingerprint": "a" * 64}],
            }
        ),
        encoding="utf-8",
    )

    loaded = load_manifest(path)

    assert loaded is not None
    assert loaded.blocks == [ManifestBlock("t", "a" * 64)]
    assert loaded.blocks[0].provenance is None


def test_load_entry_with_null_provenance_loads_as_none(tmp_path):
    path = tmp_path / "manifest.json"
    path.write_text(
        json.dumps(
            {
                "version": 1,
                "blocks": [
                    {
                        "theme": "t",
                        "fingerprint": "a" * 64,
                        "provenance": None,
                    }
                ],
            }
        ),
        encoding="utf-8",
    )

    loaded = load_manifest(path)

    assert loaded is not None
    assert loaded.blocks[0].provenance is None


def test_load_ignores_unknown_keys_inside_provenance(tmp_path):
    path = tmp_path / "manifest.json"
    path.write_text(
        json.dumps(
            {
                "version": 1,
                "blocks": [
                    {
                        "theme": "t",
                        "fingerprint": "a" * 64,
                        "provenance": {
                            "prompted_by": "CMDR Example",
                            "model": "opencode/deepseek-v4.1-flash#high",
                            "thinking_level": "high",
                            "note": "ignored",
                        },
                    }
                ],
            }
        ),
        encoding="utf-8",
    )

    loaded = load_manifest(path)

    assert loaded is not None
    assert loaded.blocks[0].provenance == PROVENANCE
    assert "note" not in loaded.blocks[0].provenance


# ---------------------------------------------------------------------------
# Corrupt manifests
# ---------------------------------------------------------------------------

CORRUPT_CASES = [
    ("bad_json", "{not json"),
    ("non_object_list", "[]"),
    ("non_object_string", '"hello"'),
    ("non_object_null", "null"),
    ("version_two", json.dumps({"version": 2, "blocks": []})),
    ("version_zero", json.dumps({"version": 0, "blocks": []})),
    ("version_missing", json.dumps({"blocks": []})),
    ("version_string", json.dumps({"version": "1", "blocks": []})),
    ("version_bool", json.dumps({"version": True, "blocks": []})),
    ("blocks_missing", json.dumps({"version": 1})),
    ("blocks_not_list", json.dumps({"version": 1, "blocks": {}})),
    (
        "block_entry_not_object",
        json.dumps({"version": 1, "blocks": ["entry"]}),
    ),
    (
        "block_missing_theme",
        json.dumps(
            {"version": 1, "blocks": [{"fingerprint": "a" * 64}]}
        ),
    ),
    (
        "block_theme_non_string",
        json.dumps(
            {"version": 1, "blocks": [{"theme": 7, "fingerprint": "a" * 64}]}
        ),
    ),
    (
        "block_theme_blank",
        json.dumps(
            {"version": 1, "blocks": [{"theme": "  ", "fingerprint": "a" * 64}]}
        ),
    ),
    (
        "block_missing_fingerprint",
        json.dumps({"version": 1, "blocks": [{"theme": "t"}]}),
    ),
    (
        "fingerprint_too_short",
        json.dumps(
            {"version": 1, "blocks": [{"theme": "t", "fingerprint": "abc"}]}
        ),
    ),
    (
        "fingerprint_63_chars",
        json.dumps(
            {"version": 1, "blocks": [{"theme": "t", "fingerprint": "a" * 63}]}
        ),
    ),
    (
        "fingerprint_65_chars",
        json.dumps(
            {"version": 1, "blocks": [{"theme": "t", "fingerprint": "a" * 65}]}
        ),
    ),
    (
        "fingerprint_non_hex",
        json.dumps(
            {"version": 1, "blocks": [{"theme": "t", "fingerprint": "g" * 64}]}
        ),
    ),
    (
        "fingerprint_non_string",
        json.dumps(
            {"version": 1, "blocks": [{"theme": "t", "fingerprint": 123}]}
        ),
    ),
    (
        "provenance_not_object_string",
        json.dumps(
            {
                "version": 1,
                "blocks": [
                    {
                        "theme": "t",
                        "fingerprint": "a" * 64,
                        "provenance": "CMDR Example",
                    }
                ],
            }
        ),
    ),
    (
        "provenance_not_object_list",
        json.dumps(
            {
                "version": 1,
                "blocks": [
                    {
                        "theme": "t",
                        "fingerprint": "a" * 64,
                        "provenance": ["prompted_by"],
                    }
                ],
            }
        ),
    ),
    (
        "provenance_not_object_number",
        json.dumps(
            {
                "version": 1,
                "blocks": [
                    {
                        "theme": "t",
                        "fingerprint": "a" * 64,
                        "provenance": 7,
                    }
                ],
            }
        ),
    ),
    (
        "provenance_missing_prompted_by",
        json.dumps(
            {
                "version": 1,
                "blocks": [
                    {
                        "theme": "t",
                        "fingerprint": "a" * 64,
                        "provenance": {
                            "model": "m",
                            "thinking_level": "high",
                        },
                    }
                ],
            }
        ),
    ),
    (
        "provenance_missing_model",
        json.dumps(
            {
                "version": 1,
                "blocks": [
                    {
                        "theme": "t",
                        "fingerprint": "a" * 64,
                        "provenance": {
                            "prompted_by": "p",
                            "thinking_level": "high",
                        },
                    }
                ],
            }
        ),
    ),
    (
        "provenance_missing_thinking_level",
        json.dumps(
            {
                "version": 1,
                "blocks": [
                    {
                        "theme": "t",
                        "fingerprint": "a" * 64,
                        "provenance": {"prompted_by": "p", "model": "m"},
                    }
                ],
            }
        ),
    ),
    (
        "provenance_blank_prompted_by",
        json.dumps(
            {
                "version": 1,
                "blocks": [
                    {
                        "theme": "t",
                        "fingerprint": "a" * 64,
                        "provenance": {
                            "prompted_by": "   ",
                            "model": "m",
                            "thinking_level": "high",
                        },
                    }
                ],
            }
        ),
    ),
    (
        "provenance_blank_model",
        json.dumps(
            {
                "version": 1,
                "blocks": [
                    {
                        "theme": "t",
                        "fingerprint": "a" * 64,
                        "provenance": {
                            "prompted_by": "p",
                            "model": "",
                            "thinking_level": "high",
                        },
                    }
                ],
            }
        ),
    ),
    (
        "provenance_blank_thinking_level",
        json.dumps(
            {
                "version": 1,
                "blocks": [
                    {
                        "theme": "t",
                        "fingerprint": "a" * 64,
                        "provenance": {
                            "prompted_by": "p",
                            "model": "m",
                            "thinking_level": "\t",
                        },
                    }
                ],
            }
        ),
    ),
    (
        "provenance_non_string_prompted_by",
        json.dumps(
            {
                "version": 1,
                "blocks": [
                    {
                        "theme": "t",
                        "fingerprint": "a" * 64,
                        "provenance": {
                            "prompted_by": 7,
                            "model": "m",
                            "thinking_level": "high",
                        },
                    }
                ],
            }
        ),
    ),
    (
        "provenance_non_string_model",
        json.dumps(
            {
                "version": 1,
                "blocks": [
                    {
                        "theme": "t",
                        "fingerprint": "a" * 64,
                        "provenance": {
                            "prompted_by": "p",
                            "model": None,
                            "thinking_level": "high",
                        },
                    }
                ],
            }
        ),
    ),
    (
        "provenance_non_string_thinking_level",
        json.dumps(
            {
                "version": 1,
                "blocks": [
                    {
                        "theme": "t",
                        "fingerprint": "a" * 64,
                        "provenance": {
                            "prompted_by": "p",
                            "model": "m",
                            "thinking_level": 3,
                        },
                    }
                ],
            }
        ),
    ),
]


def test_corrupt_provenance_error_names_provenance_and_field(tmp_path):
    path = tmp_path / "corrupt.manifest.json"
    path.write_text(
        json.dumps(
            {
                "version": 1,
                "blocks": [
                    {
                        "theme": "t",
                        "fingerprint": "a" * 64,
                        "provenance": {
                            "prompted_by": "p",
                            "model": "   ",
                            "thinking_level": "high",
                        },
                    }
                ],
            }
        ),
        encoding="utf-8",
    )

    with pytest.raises(ManifestError) as excinfo:
        load_manifest(path)

    message = str(excinfo.value)
    assert str(path) in message
    assert "blocks[0]" in message
    assert "provenance" in message
    assert "model" in message


@pytest.mark.parametrize(
    "content",
    [content for _, content in CORRUPT_CASES],
    ids=[case_id for case_id, _ in CORRUPT_CASES],
)
def test_corrupt_manifest_raises_error_naming_path(tmp_path, content):
    path = tmp_path / "corrupt.manifest.json"
    path.write_text(content, encoding="utf-8")

    with pytest.raises(ManifestError) as excinfo:
        load_manifest(path)

    message = str(excinfo.value)
    assert str(path) in message
    assert "manifest" in message.lower()
