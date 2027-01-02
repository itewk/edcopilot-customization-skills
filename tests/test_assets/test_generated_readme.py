"""Hermetic tests for the generated/README.md template shipped by all skills.

These tests verify:
1. The five assets/generated-readme.md files are byte-identical (Review Focus #4).
2. The README content documents the required mappings and push instructions.
3. The README refresh is idempotent across all five skills.
4. The template asset is neutral (no author identity strings).
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

# Add all skill script directories to sys.path for imports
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
EDCSC_SCRIPTS = (
    Path(__file__).resolve().parents[2]
    / "skills"
    / "edcopilot-space-station-chatter"
    / "scripts"
)
EDCFC_SCRIPTS = (
    Path(__file__).resolve().parents[2]
    / "skills"
    / "edcopilot-fleet-carrier-chatter"
    / "scripts"
)
EDCPE_SCRIPTS = (
    Path(__file__).resolve().parents[2]
    / "skills"
    / "edcopilot-copilot-events"
    / "scripts"
)
if str(EDCG_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(EDCG_SCRIPTS))
if str(EDCPH_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(EDCPH_SCRIPTS))
if str(EDCSC_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(EDCSC_SCRIPTS))
if str(EDCFC_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(EDCFC_SCRIPTS))
if str(EDCPE_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(EDCPE_SCRIPTS))

from edcg import cli as edcg_cli
from edcg.content.custom_file import refresh_generated_readme as edcg_refresh
from edcph import cli as edcph_cli
from edcph.write.writer import refresh_generated_readme as edcph_refresh
from edcsc import cli as edcsc_cli
from edcsc.write.writer import refresh_generated_readme as edcsc_refresh
from edcfc import cli as edcfc_cli
from edcfc.write.writer import refresh_generated_readme as edcfc_refresh
from edcpe import cli as edcpe_cli
from edcpe.write.writer import refresh_generated_readme as edcpe_refresh


def test_readme_assets_are_identical():
    """The five assets/generated-readme.md files are byte-identical (Review Focus #4)."""
    root = Path(__file__).resolve().parents[2] / "skills"
    assets = [
        root / "edcopilot-system-content" / "assets" / "generated-readme.md",
        root / "edcopilot-canned-phrases" / "assets" / "generated-readme.md",
        root / "edcopilot-space-station-chatter" / "assets" / "generated-readme.md",
        root / "edcopilot-fleet-carrier-chatter" / "assets" / "generated-readme.md",
        root / "edcopilot-copilot-events" / "assets" / "generated-readme.md",
    ]
    for asset in assets:
        assert asset.is_file(), f"missing: {asset}"
    edcg_bytes = assets[0].read_bytes()
    edcph_bytes = assets[1].read_bytes()
    edcsc_bytes = assets[2].read_bytes()
    edcfc_bytes = assets[3].read_bytes()
    edcpe_bytes = assets[4].read_bytes()
    assert edcg_bytes == edcph_bytes, "the system/canned templates differ"
    assert edcg_bytes == edcsc_bytes, "the system/space-chatter templates differ"
    assert edcg_bytes == edcfc_bytes, "the system/fleet-carrier templates differ"
    assert edcg_bytes == edcpe_bytes, "the system/copilot-events templates differ"


def test_readme_documents_mapping_and_push():
    """generated/README.md carries the required context/generated, mapping,
    push and user-token substrings."""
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
    # both feed EDCoPilot.SpeechExtensions.Custom.txt; Station-Chatter.txt feeds
    # EDCoPilot.SpaceChatter.Custom.txt; folder name = destination basename);
    # push instructions (edcph.py push / edcg.py push --system <name> /
    # edcsc.py push, or manual copy); the note that EDCoPilot's header comments
    # and user-defined tokens (e.g. @RandomShipName) live only in the live file
    # and push preserves them.
    assert "context/" in text
    assert "generated/" in text
    assert "NPC-Phrases.txt" in text
    assert "System-Colonization.txt" in text
    assert "Station-Chatter.txt" in text
    assert "Station-Events.txt" in text
    assert "Fleet-Carrier-Events.txt" in text
    assert "EDCoPilot.SpaceChatter.Custom/Station-Chatter.txt" in text
    assert (
        "EdCoPilot.SpeechExtensions.Custom/Station-Events.txt" in text
    )
    assert (
        "EdCoPilot.SpeechExtensions.Custom/Fleet-Carrier-Events.txt" in text
    )
    assert "EDCoPilot.SpeechExtensions.Custom.txt" in text
    assert "EDCoPilot.SpaceChatter.Custom.txt" in text
    assert "edcph.py push" in text
    assert "edcg.py push --system" in text
    assert "edcsc.py push" in text
    assert "edcsc.py events push" in text
    assert "edcfc.py push" in text
    assert "context/space-chatter/" in text
    assert "context/station-events/" in text
    assert "context/fleet-carrier-events/" in text
    assert "context/copilot-events/" in text
    assert "Copilot-Events-<profile>.txt" in text
    assert "edcpe.py push" in text
    assert "personality profile" in text
    assert "@RandomShipName" in text
    # Space-chatter family is comment-free and copy-pasteable; provenance is
    # in the context/space-chatter/ manifest, not in the file; a manual copy
    # of Station-Chatter.txt over the live custom file works; speech-extension
    # families keep their attribution comments unchanged.
    lowered = " ".join(text.split()).lower()
    assert "no comment lines" in lowered
    assert "no `replace` line" in lowered
    assert "comment-free" in lowered
    assert "copy-pasteable" in lowered
    assert "provenance" in lowered
    assert "manifest" in lowered
    assert "manual copy" in lowered
    assert "validates" in lowered
    assert "attribution comments" in lowered
    # Runtime-repo aware push: a git-backed live folder gets a commit (git
    # history is the rollback), a non-git folder gets a timestamped backup.
    assert "git repository" in lowered
    assert "git history is the rollback" in lowered
    assert "<state_dir>/backups/" in text
    assert "after backing up the previous live file" not in lowered
    # Five-skill wording and the five-speech-extension-family map.
    assert "all five skills" in lowered
    assert "all four skills" not in lowered
    assert "all three skills" not in lowered
    assert "five speech-extension family files" in lowered
    assert "four speech-extension family files" not in lowered
    assert "three speech-extension family files" not in lowered
    assert "profile" in lowered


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
            "model": "provider/model",
            "thinking_level": "medium",
            "timestamp": "2026-12-23T00:00:00Z",
        },
    }


def test_readme_is_idempotent_across_skills(tmp_path, monkeypatch):
    """edcg init + writes, edcph writes, the edcsc refresh and events write,
    the edcfc refresh and write, and the edcpe profile write all leave the
    README bytes identical, so all five skills agree on the shared template."""
    import json

    content = tmp_path / "content"
    content.mkdir()
    monkeypatch.setenv("EDCG_CONTENT_DEFINITIONS_ROOT", str(content))
    monkeypatch.setenv("EDCPH_CONTENT_ROOT", str(content))
    monkeypatch.setenv("EDCG_AUTO_COMMIT", "false")
    monkeypatch.setenv("EDCPH_EDCOPILOT_ROOT", str(tmp_path / "edcopilot"))
    monkeypatch.setenv("EDCPH_STATE_DIR", str(tmp_path / "state"))
    monkeypatch.setenv("EDCSC_CONTENT_ROOT", str(content))
    monkeypatch.setenv("EDCSC_EDCOPILOT_ROOT", str(tmp_path / "edcopilot"))
    monkeypatch.setenv("EDCFC_CONTENT_ROOT", str(content))
    monkeypatch.setenv("EDCFC_EDCOPILOT_ROOT", str(tmp_path / "edcopilot"))
    monkeypatch.setenv("EDCPE_CONTENT_ROOT", str(content))
    monkeypatch.setenv("EDCPE_EDCOPILOT_ROOT", str(tmp_path / "edcopilot"))
    monkeypatch.setenv("EDCPE_STATE_DIR", str(tmp_path / "state"))
    monkeypatch.delenv("EDCPE_PROFILE", raising=False)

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

    # edcsc's README refresh: still byte-identical, and the family files are
    # untouched by the README refresh.
    edcg_family = (
        content / "generated" / "EdCoPilot.SpeechExtensions.Custom" / "System-Colonization.txt"
    )
    edcg_family_before = edcg_family.read_bytes()
    edcsc_refresh(readme)
    assert readme.read_bytes() == first, "edcsc README refresh changed the README bytes"
    assert family.read_bytes() == family_before, "edcsc README refresh perturbed the NPC family file"
    assert edcg_family.read_bytes() == edcg_family_before, (
        "edcsc README refresh perturbed the system family file"
    )

    # edcsc events write: the events family writer refreshes the README
    # byte-identically too, and leaves the sibling family files untouched.
    events_rules = content / "context" / "station-events" / (
        "edcopilot-space-station-chatter.events.rules.json"
    )
    events_rules.parent.mkdir(parents=True, exist_ok=True)
    events_rules.write_text(
        json.dumps(
            {
                "replace_shipped": False,
                "target_total": 0,
                "target_overrides": [
                    {"pattern": "StationChatterDockingRequest", "count": 1}
                ],
                "themes": [],
                "tone": [],
                "banned_words": [],
                "lore_sources": [],
                "canon_as_reality": True,
                "language": "English",
            }
        ),
        encoding="utf-8",
    )
    events_payload = tmp_path / "events-payload.json"
    events_payload.write_text(
        json.dumps(
            {
                "blocks": [
                    {
                        "tag": "StationChatterDockingRequest",
                        "lines": ["Control, this is <callsign>."],
                        "provenance": {
                            "prompted_by": "test",
                            "model": "provider/model",
                            "thinking_level": "medium",
                        },
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    assert (
        edcsc_cli.main(
            ["events", "write", "--payload", str(events_payload)]
        )
        == 0
    )
    assert readme.read_bytes() == first, (
        "edcsc events write changed the README bytes"
    )
    assert family.read_bytes() == family_before, (
        "edcsc events write perturbed the NPC family file"
    )
    assert edcg_family.read_bytes() == edcg_family_before, (
        "edcsc events write perturbed the system family file"
    )
    events_family = (
        content / "generated" / "EdCoPilot.SpeechExtensions.Custom" / "Station-Events.txt"
    )
    events_family_before = events_family.read_bytes()

    # edcfc's README refresh: still byte-identical, and the sibling family
    # files are untouched by the README refresh.
    edcfc_refresh(readme)
    assert readme.read_bytes() == first, "edcfc README refresh changed the README bytes"
    assert family.read_bytes() == family_before, (
        "edcfc README refresh perturbed the NPC family file"
    )
    assert edcg_family.read_bytes() == edcg_family_before, (
        "edcfc README refresh perturbed the system family file"
    )
    assert events_family.read_bytes() == events_family_before, (
        "edcfc README refresh perturbed the station-events family file"
    )

    # edcfc write: the fleet-carrier family writer refreshes the README
    # byte-identically too, and leaves the sibling family files untouched.
    fleet_rules = content / "context" / "fleet-carrier-events" / (
        "edcopilot-fleet-carrier-chatter.rules.json"
    )
    fleet_rules.parent.mkdir(parents=True, exist_ok=True)
    fleet_rules.write_text(
        json.dumps(
            {
                "replace_shipped": False,
                "target_total": 0,
                "target_overrides": [
                    {"pattern": "FleetCarrierOwnerWelcome", "count": 1}
                ],
                "themes": [],
                "plots": [],
                "tone": [],
                "banned_words": [],
                "lore_sources": [],
                "canon_as_reality": True,
                "language": "English",
            }
        ),
        encoding="utf-8",
    )
    fleet_payload = tmp_path / "fleet-payload.json"
    fleet_payload.write_text(
        json.dumps(
            {
                "blocks": [
                    {
                        "tag": "FleetCarrierOwnerWelcome",
                        "lines": ["[<fccaptain>] Welcome to <stationname>."],
                    }
                ],
                "provenance": {
                    "prompted_by": "test",
                    "model": "provider/model",
                    "thinking_level": "medium",
                },
            }
        ),
        encoding="utf-8",
    )
    assert edcfc_cli.main(["write", "--payload", str(fleet_payload)]) == 0
    fleet_family = (
        content
        / "generated"
        / "EdCoPilot.SpeechExtensions.Custom"
        / "Fleet-Carrier-Events.txt"
    )
    assert fleet_family.is_file()
    fleet_family_before = fleet_family.read_bytes()
    assert readme.read_bytes() == first, "edcfc write changed the README bytes"
    assert family.read_bytes() == family_before, (
        "edcfc write perturbed the NPC family file"
    )
    assert edcg_family.read_bytes() == edcg_family_before, (
        "edcfc write perturbed the system family file"
    )
    assert events_family.read_bytes() == events_family_before, (
        "edcfc write perturbed the station-events family file"
    )

    # A second edcfc refresh and write stay identical and leave the fleet
    # family file untouched.
    edcfc_refresh(readme)
    assert readme.read_bytes() == first, "second edcfc README refresh changed the README bytes"
    assert fleet_family.read_bytes() == fleet_family_before, (
        "edcfc README refresh perturbed the fleet family file"
    )
    assert edcfc_cli.main(["write", "--payload", str(fleet_payload)]) == 0
    assert readme.read_bytes() == first, "second edcfc write changed the README bytes"
    assert fleet_family.read_bytes() == fleet_family_before, (
        "second edcfc write perturbed the fleet family file"
    )

    # edcpe creates a profile under context/copilot-events/profiles/ demo.json,
    # configures it through the CLI and writes a copilot-events family payload:
    # the README stays byte-identical and every sibling family is untouched.
    master = tmp_path / "edcopilot" / "working" / "EDCoPilot.SpeechExtensions.txt"
    master.parent.mkdir(parents=True, exist_ok=True)
    master.write_text(
        "<!-- shipped SpeechExtensions master fixture -->\n"
        "@FSSEarthlikeWorldDiscovered\n"
        "Earthlike world found, <cmdrname>.\n",
        encoding="utf-8",
    )
    assert (
        edcpe_cli.main(["profile", "new", "demo", "--label", "Demo"])
        == 0
    )
    assert (
        content / "context" / "copilot-events" / "profiles" / "demo.json"
    ).is_file()
    assert edcpe_cli.main(["rules", "set", "target_total", "0"]) == 0
    assert (
        edcpe_cli.main(
            ["rules", "target-add", "FSSEarthlikeWorldDiscovered", "1"]
        )
        == 0
    )
    assert (
        edcpe_cli.main(["rules", "list-set", "personality", "Demo pilot"])
        == 0
    )
    assert (
        edcpe_cli.main(
            [
                "rules",
                "theme-add",
                "life",
                "--description",
                "Life aboard.",
                "--count",
                "1",
            ]
        )
        == 0
    )
    copilot_payload = tmp_path / "copilot-payload.json"
    copilot_payload.write_text(
        json.dumps(
            {
                "blocks": [
                    {
                        "tag": "FSSEarthlikeWorldDiscovered",
                        "lines": ["Earthlike world found, <cmdrname>."],
                    }
                ],
                "provenance": {
                    "prompted_by": "test",
                    "model": "provider/model",
                    "thinking_level": "medium",
                },
            }
        ),
        encoding="utf-8",
    )
    assert (
        edcpe_cli.main(["write", "--payload", str(copilot_payload)]) == 0
    )
    copilot_family = (
        content
        / "generated"
        / "EdCoPilot.SpeechExtensions.Custom"
        / "Copilot-Events-demo.txt"
    )
    assert copilot_family.is_file()
    copilot_family_before = copilot_family.read_bytes()
    assert readme.read_bytes() == first, "edcpe write changed the README bytes"
    assert family.read_bytes() == family_before, (
        "edcpe write perturbed the NPC family file"
    )
    assert edcg_family.read_bytes() == edcg_family_before, (
        "edcpe write perturbed the system family file"
    )
    assert events_family.read_bytes() == events_family_before, (
        "edcpe write perturbed the station-events family file"
    )
    assert fleet_family.read_bytes() == fleet_family_before, (
        "edcpe write perturbed the fleet family file"
    )

    # edcpe's README refresh and a second write stay identical and leave the
    # copilot family and the sibling families untouched.
    edcpe_refresh(readme)
    assert readme.read_bytes() == first, "edcpe README refresh changed the README bytes"
    assert copilot_family.read_bytes() == copilot_family_before, (
        "edcpe README refresh perturbed the copilot family file"
    )
    assert (
        edcpe_cli.main(["write", "--payload", str(copilot_payload)]) == 0
    )
    assert readme.read_bytes() == first, "second edcpe write changed the README bytes"
    assert copilot_family.read_bytes() == copilot_family_before, (
        "second edcpe write perturbed the copilot family file"
    )
    assert fleet_family.read_bytes() == fleet_family_before, (
        "second edcpe write perturbed the fleet family file"
    )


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
    """The template must be neutral (no real commander names, no first-person voice)."""
    import re
    root = Path(__file__).resolve().parents[2] / "skills"
    assets = [
        root / "edcopilot-system-content" / "assets" / "generated-readme.md",
        root / "edcopilot-canned-phrases" / "assets" / "generated-readme.md",
        root / "edcopilot-space-station-chatter" / "assets" / "generated-readme.md",
        root / "edcopilot-fleet-carrier-chatter" / "assets" / "generated-readme.md",
        root / "edcopilot-copilot-events" / "assets" / "generated-readme.md",
    ]
    cmdr_name_re = re.compile(r"\bCMDR\s+([A-Za-z][A-Za-z0-9_]*)")
    first_person_re = re.compile(r"\bI\b|\bmy\b|\bI'm\b")
    for asset in assets:
        text = asset.read_text(encoding="utf-8")
        names = [
            match.group(0)
            for match in cmdr_name_re.finditer(text)
            if match.group(1) not in {"Example", "Your"}
        ]
        assert names == [], f"commander name leaked into {asset}: {names}"
        assert first_person_re.search(text) is None, (
            f"first-person voice in {asset}"
        )


if __name__ == "__main__":
    pytest.main([__file__, "-q"])
