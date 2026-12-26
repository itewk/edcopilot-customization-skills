"""Hermetic tests for the ``status`` command.

``status`` always exits 0 and prints five lines: content root, edcopilot
root, rules state (not configured / invalid / configured), generated state
(missing / invalid / counts + manifest sync), and live state
(missing / identical to generated / differs from generated).
"""

from __future__ import annotations

from edcsc import cli
from edcsc.state.rules import Rules, Theme, save_rules
from edcsc.write.writer import push_family, write_content


def paths(tmp_path):
    return {
        "rules": (
            tmp_path
            / "context"
            / "space-chatter"
            / "edcopilot-space-chatter.rules.json"
        ),
        "manifest": (
            tmp_path
            / "context"
            / "space-chatter"
            / "edcopilot-space-chatter.manifest.json"
        ),
        "family": (
            tmp_path
            / "generated"
            / "EDCoPilot.SpaceChatter.Custom"
            / "Station-Chatter.txt"
        ),
        "custom": tmp_path / "edcopilot" / "User custom files",
        "live": (
            tmp_path
            / "edcopilot"
            / "User custom files"
            / "EDCoPilot.SpaceChatter.Custom.txt"
        ),
    }


def prov():
    return {
        "prompted_by": "CMDR Example",
        "model": "opencode/deepseek-v4.1-flash",
        "thinking_level": "high",
    }


def set_env(tmp_path, monkeypatch):
    monkeypatch.setenv("EDCSC_CONTENT_ROOT", str(tmp_path))
    monkeypatch.setenv("EDCSC_EDCOPILOT_ROOT", str(tmp_path / "edcopilot"))
    (tmp_path / "edcopilot" / "User custom files").mkdir(
        parents=True, exist_ok=True
    )


def two_theme_rules():
    return Rules(
        total_conversations=5,
        min_turns=2,
        max_turns=4,
        themes=[
            Theme("traffic", "Traffic control exchanges.", count=2),
            Theme("lore", "Local lore exchanges.", percent=60),
        ],
    )


def five_blocks():
    return [
        {
            "theme": "traffic",
            "lines": [
                "[<ship1>] Requesting docking clearance at <stationname>.",
                "[<stationname>] Cleared to pad one, <cmdrname>.",
            ],
        },
        {
            "theme": "traffic",
            "lines": [
                "[<ship2>] Inbound from <starsystem> with cargo for <stationname>.",
                "[<stationname>] Proceed to pad two and hold.",
            ],
        },
        {
            "theme": "lore",
            "lines": [
                "[<ship3>] Did the relay at <stationname> reopen overnight?",
                "[<stationname>] It reopened at dawn after the repair crew finished.",
            ],
        },
        {
            "theme": "lore",
            "lines": [
                "[<ship4>] I heard the old beacon near <randomstarsystem> is quiet.",
                "[<stationname>] Quiet is what the engineers wanted.",
            ],
        },
        {
            "theme": "lore",
            "lines": [
                "[<ship1>] Any word on the missing freighter near <stationname>?",
                "[<stationname>] The port authority found its beacon signal.",
            ],
        },
    ]


def seed_pushed(tmp_path):
    p = paths(tmp_path)
    rules = two_theme_rules()
    save_rules(p["rules"], rules)
    write_content(
        {"blocks": five_blocks(), "provenance": prov()},
        family_path=p["family"],
        manifest_path=p["manifest"],
        rules=rules,
        master_tokens=set(),
        master_present=False,
        default_prompted_by=None,
    )
    assert "<!--" not in p["family"].read_text(encoding="utf-8")
    push_family(p["family"], p["live"], p["custom"])
    return p


def test_status_unconfigured_state_exits_0(
    tmp_path, clean_env, monkeypatch, capsys
):
    # Pin the EDCoPilot root under tmp_path so the default C:/EDCoPilot on a
    # developer machine cannot leak a live file into the hermetic test.
    edcopilot = tmp_path / "edcopilot"
    monkeypatch.setenv("EDCSC_EDCOPILOT_ROOT", str(edcopilot))
    assert cli.main(["status"]) == 0

    captured = capsys.readouterr()
    assert captured.err == ""
    lines = captured.out.splitlines()
    assert lines[0] == f"content root: {tmp_path}"
    assert lines[1] == f"edcopilot root: {edcopilot}"
    assert lines[2] == f"rules: not configured ({paths(tmp_path)['rules']})"
    assert lines[3] == "generated: missing"
    assert lines[4] == "live: missing"
    assert len(lines) == 5


def test_status_configured_written_pushed_identical(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_env(tmp_path, monkeypatch)
    p = seed_pushed(tmp_path)

    assert cli.main(["status"]) == 0

    captured = capsys.readouterr()
    assert captured.err == ""
    lines = captured.out.splitlines()
    assert lines[0] == f"content root: {tmp_path}"
    assert lines[1] == f"edcopilot root: {tmp_path / 'edcopilot'}"
    assert lines[2] == (
        "rules: configured (5 conversation(s), 2 theme(s), turns 2-4)"
    )
    assert lines[3] == (
        "generated: 5 conversation(s), manifest synced"
    )
    assert lines[4] == "live: identical to generated"
    assert len(lines) == 5


def test_status_single_theme_and_live_missing(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_env(tmp_path, monkeypatch)
    p = paths(tmp_path)
    rules = Rules(
        total_conversations=1,
        min_turns=2,
        max_turns=4,
        themes=[Theme("traffic", "Traffic control.", count=1)],
    )
    save_rules(p["rules"], rules)
    write_content(
        {
            "blocks": [
                {
                    "theme": "traffic",
                    "lines": [
                        "[<ship1>] Requesting docking clearance.",
                        "[<stationname>] Cleared to pad one, <cmdrname>.",
                    ],
                }
            ],
            "provenance": prov(),
        },
        family_path=p["family"],
        manifest_path=p["manifest"],
        rules=rules,
        master_tokens=set(),
        master_present=False,
        default_prompted_by=None,
    )

    assert cli.main(["status"]) == 0

    lines = capsys.readouterr().out.splitlines()
    assert lines[2] == (
        "rules: configured (1 conversation(s), 1 theme(s), turns 2-4)"
    )
    assert lines[3] == "generated: 1 conversation(s), manifest synced"
    assert lines[4] == "live: missing"


def test_status_edited_live_differs(tmp_path, clean_env, monkeypatch, capsys):
    set_env(tmp_path, monkeypatch)
    p = seed_pushed(tmp_path)
    p["live"].write_bytes(p["live"].read_bytes() + b"extra line\r\n")

    assert cli.main(["status"]) == 0

    lines = capsys.readouterr().out.splitlines()
    assert lines[4] == "live: differs from generated"


def test_status_live_with_comment_differs(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_env(tmp_path, monkeypatch)
    p = seed_pushed(tmp_path)
    p["live"].write_bytes(b"<!-- note -->\n" + p["live"].read_bytes())

    assert cli.main(["status"]) == 0

    lines = capsys.readouterr().out.splitlines()
    assert lines[4] == "live: differs from generated"


def test_status_live_without_generated_differs(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_env(tmp_path, monkeypatch)
    p = paths(tmp_path)
    p["live"].write_text(
        "[example]\n[<ship1>] live only\n[\\example]\n", encoding="utf-8"
    )

    assert cli.main(["status"]) == 0

    lines = capsys.readouterr().out.splitlines()
    assert lines[3] == "generated: missing"
    assert lines[4] == "live: differs from generated"


def test_status_corrupt_rules_exits_0_invalid(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_env(tmp_path, monkeypatch)
    p = paths(tmp_path)
    p["rules"].parent.mkdir(parents=True)
    p["rules"].write_text("{not json", encoding="utf-8")

    assert cli.main(["status"]) == 0

    lines = capsys.readouterr().out.splitlines()
    assert lines[2].startswith(f"rules: invalid ({p['rules']}): ")
    assert "corrupt rules file" in lines[2]
    assert lines[3] == "generated: missing"
    assert lines[4] == "live: missing"


def test_status_invalid_generated_file_exits_0(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_env(tmp_path, monkeypatch)
    p = paths(tmp_path)
    p["family"].parent.mkdir(parents=True)
    p["family"].write_text("stray text\n", encoding="utf-8")

    assert cli.main(["status"]) == 0

    lines = capsys.readouterr().out.splitlines()
    assert lines[3].startswith("generated: invalid (unexpected line outside")


def test_status_manifest_unsynced(tmp_path, clean_env, monkeypatch, capsys):
    set_env(tmp_path, monkeypatch)
    p = paths(tmp_path)
    rules = Rules(
        total_conversations=1,
        min_turns=2,
        max_turns=4,
        themes=[Theme("traffic", "Traffic control.", count=1)],
    )
    save_rules(p["rules"], rules)
    write_content(
        {
            "blocks": [
                {
                    "theme": "traffic",
                    "lines": [
                        "[<ship1>] Requesting docking clearance.",
                        "[<stationname>] Cleared to pad one, <cmdrname>.",
                    ],
                }
            ],
            "provenance": prov(),
        },
        family_path=p["family"],
        manifest_path=p["manifest"],
        rules=rules,
        master_tokens=set(),
        master_present=False,
        default_prompted_by=None,
    )
    p["manifest"].unlink()

    assert cli.main(["status"]) == 0

    lines = capsys.readouterr().out.splitlines()
    assert lines[3] == "generated: 1 conversation(s), manifest unsynced"


def test_status_prints_exactly_five_prose_lines(
    tmp_path, clean_env, monkeypatch, capsys
):
    set_env(tmp_path, monkeypatch)
    assert cli.main(["status"]) == 0
    out = capsys.readouterr().out
    assert out.endswith("\n")
    assert len(out.splitlines()) == 5
