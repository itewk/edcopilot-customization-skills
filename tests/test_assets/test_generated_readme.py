"""Hermetic tests for the generated/README.md template shipped by both skills.

These tests verify:
1. The two assets/generated-readme.md files are byte-identical (Review Focus #4).
2. The README content documents the required mappings and push instructions.
3. The README refresh is idempotent across skills (edcph write then edcg write).
4. The template asset is neutral (no author identity strings).
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

# Add both skill script directories to sys.path for imports
EDCG_SCRIPTS = (
    Path(__file__).resolve().parents[2]
    / "skills"
    / "edcopilot-system-content"
    / "scripts"
)
EDCPH_SCRIPTS = (
    Path(__file__).resolve().parents[2]
    / "skills"
    / "edcopilot-canned-phrases"
    / "scripts"
)
if str(EDCG_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(EDCG_SCRIPTS))
if str(EDCPH_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(EDCPH_SCRIPTS))

from edcg import cli as edcg_cli
from edcg.content.custom_file import refresh_generated_readme as edcg_refresh
from edcph import cli as edcph_cli
from edcph.install.writer import refresh_generated_readme as edcph_refresh


def test_readme_assets_are_identical():
    """The two assets/generated-readme.md files are byte-identical (Review Focus #4)."""
    edcg_asset = (
        Path(__file__).resolve().parents[2]
        / "skills"
        / "edcopilot-system-content"
        / "assets"
        / "generated-readme.md"
    )
    edcph_asset = (
        Path(__file__).resolve().parents[2]
        / "skills"
        / "edcopilot-canned-phrases"
        / "assets"
        / "generated-readme.md"
    )
    assert edcg_asset.is_file(), f"missing: {edcg_asset}"
    assert edcph_asset.is_file(), f"missing: {edcph_asset}"
    edcg_bytes = edcg_asset.read_bytes()
    edcph_bytes = edcph_asset.read_bytes()
    assert edcg_bytes == edcph_bytes, "the two template assets differ"


def test_readme_documents_mapping_and_push():
    """generated/README.md contains the four required substrings."""
    asset = (
        Path(__file__).resolve().parents[2]
        / "skills"
        / "edcopilot-system-content"
        / "assets"
        / "generated-readme.md"
    )
    text = asset.read_text(encoding="utf-8")
    # Required content (substring-asserted): the context/ vs generated/ split;
    # the family->destination map (NPC-Phrases.txt AND System-Colonization.txt
    # both feed EDCoPilot.SpeechExtensions.Custom.txt; folder name = destination
    # basename); push instructions (edcph.py push / edcg.py push --system <name>,
    # or manual copy); the note that EDCoPilot's header comments and user-defined
    # tokens (e.g. @RandomShipName) live only in the live file and push preserves them.
    assert "context/" in text
    assert "generated/" in text
    assert "NPC-Phrases.txt" in text
    assert "System-Colonization.txt" in text
    assert "EDCoPilot.SpeechExtensions.Custom.txt" in text
    assert "edcph.py push" in text
    assert "edcg.py push --system" in text
    assert "@RandomShipName" in text


def _edcph_payload() -> dict:
    """A minimal valid edcph write payload."""
    return {
        "blocks": [
            {
                "tag": "Greeting",
                "associate_keys": ["Welcome"],
                "lines": ["Welcome back, Commander"],
            }
        ],
        "provenance": {
            "generator": "test",
            "version": "1.0.0",
            "prompted_by": "test",
            "model": "lmstudio/qwen/qwen4-35b-a3b",
            "thinking_level": "medium",
            "timestamp": "2026-12-23T00:00:00Z",
        },
    }


def test_readme_is_idempotent_across_skills(tmp_path, monkeypatch):
    """edcg init + writes, then edcph write: README bytes identical each time."""
    import json

    content = tmp_path / "content"
    content.mkdir()
    monkeypatch.setenv("EDCG_CONTENT_DEFINITIONS_ROOT", str(content))
    monkeypatch.setenv("EDCPH_CONTENT_ROOT", str(content))
    monkeypatch.setenv("EDCG_AUTO_COMMIT", "false")
    monkeypatch.setenv("EDCPH_EDCOPILOT_ROOT", str(tmp_path / "edcopilot"))
    monkeypatch.setenv("EDCPH_STATE_DIR", str(tmp_path / "state"))

    # edcg init is the README's creator.
    assert edcg_cli.main(["init", "--no-git"]) == 0
    readme = content / "generated" / "README.md"
    assert readme.is_file()
    first = readme.read_bytes()
    assert first == (
        Path(__file__).resolve().parents[2]
        / "skills"
        / "edcopilot-canned-phrases"
        / "assets"
        / "generated-readme.md"
    ).read_bytes(), "init wrote something other than the shipped template"

    # edcg write_content refreshes the README in place (it exists after init).
    from edcg.content.custom_file import write_content
    write_content(system_name="Test System", content_block="@TestTag\nTest line\n")
    second = readme.read_bytes()
    assert second == first, "edcg write_content changed the README bytes"

    # edcph write: the README is refreshed byte-identically.
    payload_file = tmp_path / "payload.json"
    payload_file.write_text(json.dumps(_edcph_payload()), encoding="utf-8")
    assert edcph_cli.main(["write", "--payload", str(payload_file)]) == 0
    third = readme.read_bytes()
    assert third == first, "edcph write changed the README bytes"

    # A second edcph write: still identical, and the family file is untouched
    # by the README refresh (the two writes produce the same family bytes).
    family = content / "generated" / "EdCoPilot.SpeechExtensions.Custom" / "NPC-Phrases.txt"
    family_before = family.read_bytes()
    assert edcph_cli.main(["write", "--payload", str(payload_file)]) == 0
    assert family.read_bytes() == family_before, "README refresh perturbed the family file"
    assert readme.read_bytes() == first, "second edcph write changed the README bytes"


def test_edcph_write_creates_generated_readme_on_an_empty_root(tmp_path, monkeypatch):
    """The first edcph write against an empty content root creates generated/
    with both the family file and the README (Review Focus #2)."""
    import json

    content = tmp_path / "content"
    content.mkdir()
    monkeypatch.setenv("EDCPH_CONTENT_ROOT", str(content))
    monkeypatch.setenv("EDCPH_EDCOPILOT_ROOT", str(tmp_path / "edcopilot"))
    monkeypatch.setenv("EDCPH_STATE_DIR", str(tmp_path / "state"))

    payload_file = tmp_path / "payload.json"
    payload_file.write_text(json.dumps(_edcph_payload()), encoding="utf-8")
    assert edcph_cli.main(["write", "--payload", str(payload_file)]) == 0

    generated = content / "generated"
    assert (generated / "EdCoPilot.SpeechExtensions.Custom" / "NPC-Phrases.txt").is_file()
    readme = generated / "README.md"
    assert readme.is_file()
    assert readme.read_bytes() == (
        Path(__file__).resolve().parents[2]
        / "skills"
        / "edcopilot-canned-phrases"
        / "assets"
        / "generated-readme.md"
    ).read_bytes()


def test_edcg_write_content_does_not_create_a_missing_readme(tmp_path, monkeypatch):
    """write_content refreshes an existing README but never creates one:
    init is the creator, and write_content must not leave an untracked file
    in the content repository (the e2e clean-tree pin)."""
    content = tmp_path / "content"
    content.mkdir()
    monkeypatch.setenv("EDCG_CONTENT_DEFINITIONS_ROOT", str(content))
    monkeypatch.setenv("EDCG_AUTO_COMMIT", "false")

    from edcg.content.custom_file import write_content
    write_content(system_name="Test System", content_block="@TestTag\nTest line\n")

    family = content / "generated" / "EdCoPilot.SpeechExtensions.Custom" / "System-Colonization.txt"
    assert family.is_file()
    assert not (content / "generated" / "README.md").exists()


def test_edcg_init_commits_the_readme(tmp_path, monkeypatch):
    """init stages generated/README.md in the scaffolding commit, leaving the
    content repository's working tree clean."""
    from support import run_git

    monkeypatch.setenv("GIT_AUTHOR_NAME", "Init Test")
    monkeypatch.setenv("GIT_AUTHOR_EMAIL", "init@example.com")
    monkeypatch.setenv("GIT_COMMITTER_NAME", "Init Test")
    monkeypatch.setenv("GIT_COMMITTER_EMAIL", "init@example.com")
    monkeypatch.chdir(tmp_path)

    assert edcg_cli.main(["init"]) == 0
    readme = tmp_path / "generated" / "README.md"
    assert readme.is_file()
    assert run_git(tmp_path, "status", "--porcelain").strip() == ""
    tracked = run_git(tmp_path, "ls-files", "generated/README.md").strip()
    assert tracked == "generated/README.md"


def test_readme_template_asset_has_no_identity_strings():
    """The template must be neutral (no author identity, no first-person voice)."""
    import re
    asset = (
        Path(__file__).resolve().parents[2]
        / "skills"
        / "edcopilot-system-content"
        / "assets"
        / "generated-readme.md"
    )
    text = asset.read_text(encoding="utf-8")
    identity_re = re.compile(r"ii-?42|skyrunner42|skyrunner", re.IGNORECASE)
    first_person_re = re.compile(r"\bI\b|\bmy\b|\bI'm\b")
    assert identity_re.search(text) is None, "author identity leaked into the template"
    assert first_person_re.search(text) is None, "first-person voice in the template"


if __name__ == "__main__":
    pytest.main([__file__, "-q"])
