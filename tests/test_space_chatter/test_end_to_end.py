"""Hermetic end-to-end flow through ``edcsc.cli.main``.

Starts from empty tmp content and EDCoPilot roots (with a shipped master file
that mentions ``<callsign>``), configures rules, writes a 3-block payload,
validates, inspects ``content``, pushes, then rewrites and pushes again to
prove backups hold the previous live bytes and ``status`` stays accurate. A
second flow runs the same loop against a git-backed runtime folder with a
bare ``origin`` remote, proving each push commits only the live file and that
the agent's ``git push`` delivers the runtime commit to the remote.
"""

from __future__ import annotations

import json
import subprocess

from edcsc import cli

CO_AUTHOR = (
    "🤖 OpenCode (opencode/deepseek-v4.1-flash#max) <noreply@opencode.ai>"
)
RUNTIME_COMMIT_SUBJECT = "feat: deploy space chatter custom file"


def git(cwd, *args, check=True):
    """Run git in ``cwd`` and return stdout (UTF-8)."""
    return subprocess.run(
        ["git", *args],
        cwd=cwd,
        check=check,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    ).stdout


def payload_blocks(variant: int):
    tag = "" if variant == 0 else " Stand by."
    return [
        {
            "theme": "routine",
            "lines": [
                "[<ship1>] Tower, <callsign> requesting docking clearance for "
                f"<cmdrname>.{tag}",
                f"[<stationname>] <callsign>, cleared to pad two, <cmdrname>.{tag}",
            ],
        },
        {
            "theme": "routine",
            "lines": [
                f"[<ship2>] <stationname>, <callsign> inbound from <starsystem>.{tag}",
                f"[<stationname>] <callsign>, hold at the marker for a freighter.{tag}",
            ],
        },
        {
            "theme": "routine",
            "lines": [
                f"[<ship3>] <stationname>, <callsign> departing pad four.{tag}",
                "[<stationname>] <callsign>, corridor is clear, safe flight "
                f"<cmdrname>.{tag}",
            ],
        },
    ]


def write_payload(path, variant: int):
    document = {
        "blocks": payload_blocks(variant),
        "provenance": {
            "prompted_by": "CMDR Example",
            "model": "opencode/deepseek-v4.1-flash",
            "thinking_level": "high",
        },
    }
    path.write_text(json.dumps(document, indent=2), encoding="utf-8")
    return path


def test_end_to_end_space_chatter_flow(
    tmp_path, clean_env, monkeypatch, capsys
):
    content_root = tmp_path
    edcopilot = tmp_path / "edcopilot"
    custom_dir = edcopilot / "User custom files"
    custom_dir.mkdir(parents=True)
    working = edcopilot / "working"
    working.mkdir(parents=True)
    (working / "EDCoPilot.SpaceChatter.txt").write_text(
        "[example]\n"
        "[<stationname>] Tower to <callsign>, report inbound.\n"
        "[\\example]\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("EDCSC_CONTENT_ROOT", str(content_root))
    monkeypatch.setenv("EDCSC_EDCOPILOT_ROOT", str(edcopilot))

    # doctor: roots present, master present, optional state warns only.
    assert cli.main(["doctor"]) == 0
    doctor_out = capsys.readouterr().out
    assert (
        f"OK   content root: {content_root} (source: EDCSC_CONTENT_ROOT)"
        in doctor_out
    )
    assert (
        f"OK   edcopilot root: {edcopilot} "
        "(source: EDCSC_EDCOPILOT_ROOT)" in doctor_out
    )
    assert "OK   custom files folder:" in doctor_out
    assert f"WARN runtime repo: {custom_dir} is not a git repository" in doctor_out
    assert "OK   master file:" in doctor_out
    assert "WARN rules file:" in doctor_out

    # Configure the rules plan through the CLI.
    for key, value in (
        ("total_conversations", "3"),
        ("min_turns", "2"),
        ("max_turns", "3"),
    ):
        assert cli.main(["rules", "set", key, value]) == 0
        capsys.readouterr()
    assert (
        cli.main(
            [
                "rules",
                "theme-add",
                "routine",
                "--description",
                "Routine arrivals and departures.",
                "--percent",
                "100",
            ]
        )
        == 0
    )
    capsys.readouterr()
    assert (
        cli.main(["rules", "list-set", "tone", "dry traffic control"]) == 0
    )
    capsys.readouterr()
    assert cli.main(["rules", "targets"]) == 0
    targets_out = capsys.readouterr().out
    assert "routine: 3 (percent 100)" in targets_out
    assert "total: 3/3" in targets_out
    assert cli.main(["rules", "show"]) == 0
    rules_document = json.loads(capsys.readouterr().out)
    assert rules_document["tone"] == ["dry traffic control"]
    assert "replace_shipped" not in rules_document

    family = (
        content_root
        / "generated"
        / "EDCoPilot.SpaceChatter.Custom"
        / "Station-Chatter.txt"
    )
    live = custom_dir / "EDCoPilot.SpaceChatter.Custom.txt"
    backups_dir = custom_dir / "backups"

    # First write, validate, content inspection, and a status check.
    payload_path = write_payload(tmp_path / "payload.json", 0)
    assert cli.main(["write", "--payload", str(payload_path)]) == 0
    write_out = capsys.readouterr()
    assert "wrote 3 conversation(s)" in write_out.out
    assert write_out.err == ""
    family_text = family.read_text(encoding="utf-8")
    assert "<!--" not in family_text
    assert family_text.splitlines()[0] == "[example]"
    assert "REPLACE" not in family_text
    assert cli.main(["validate"]) == 0
    validate_out = capsys.readouterr()
    assert validate_out.out == ""
    assert validate_out.err == ""
    assert cli.main(["content"]) == 0
    content = json.loads(capsys.readouterr().out)
    assert content["present"] is True
    assert "replace_shipped" not in content
    assert len(content["blocks"]) == 3
    assert all(block["theme"] == "routine" for block in content["blocks"])
    assert content["themes"] == {"routine": 3}
    assert content["manifest_synced"] is True
    assert all(
        block["provenance"]["model"] == "opencode/deepseek-v4.1-flash"
        for block in content["blocks"]
    )

    assert cli.main(["status"]) == 0
    status_out = capsys.readouterr().out
    assert (
        "rules: configured (3 conversation(s), 1 theme(s), turns 2-3)"
        in status_out
    )
    assert "generated: 3 conversation(s), manifest synced" in status_out
    assert "live: missing" in status_out

    # First push: no prior live file, so no backup is created.
    first_family_bytes = family.read_bytes()
    assert cli.main(["push"]) == 0
    first_push_out = capsys.readouterr()
    assert first_push_out.out == (
        "edcsc: pushed 3 conversation(s); no previous live content to back "
        "up\n"
    )
    assert first_push_out.err == ""
    assert live.read_bytes() == first_family_bytes
    assert b"<!--" not in first_family_bytes
    assert not backups_dir.exists()
    assert cli.main(["validate", "--live"]) == 0
    live_validate_out = capsys.readouterr()
    assert live_validate_out.out == ""
    assert live_validate_out.err == ""

    # Modify the payload, rewrite, validate, push again.
    payload_path = write_payload(tmp_path / "payload.json", 1)
    assert cli.main(["write", "--payload", str(payload_path)]) == 0
    capsys.readouterr()
    second_family_text = family.read_text(encoding="utf-8")
    assert "<!--" not in second_family_text
    assert second_family_text.splitlines()[0] == "[example]"
    assert "REPLACE" not in second_family_text
    assert cli.main(["validate"]) == 0
    capsys.readouterr()
    second_family_bytes = family.read_bytes()
    assert second_family_bytes != first_family_bytes
    assert cli.main(["push"]) == 0
    second_push_out = capsys.readouterr()
    assert "pushed 3 conversation(s)" in second_push_out.out
    assert "backup:" in second_push_out.out
    backups = sorted(backups_dir.iterdir())
    assert len(backups) == 1
    assert backups[0].read_bytes() == first_family_bytes
    assert live.read_bytes() == second_family_bytes
    assert b"<!--" not in second_family_bytes
    assert cli.main(["validate", "--live"]) == 0
    live_validate_out = capsys.readouterr()
    assert live_validate_out.out == ""
    assert live_validate_out.err == ""

    assert cli.main(["status"]) == 0
    final_status = capsys.readouterr().out
    assert (
        "rules: configured (3 conversation(s), 1 theme(s), turns 2-3)"
        in final_status
    )
    assert "generated: 3 conversation(s), manifest synced" in final_status
    assert "live: identical to generated" in final_status


def test_git_backed_runtime_end_to_end_with_bare_remote(
    tmp_path, clean_env, monkeypatch, capsys
):
    content_root = tmp_path
    edcopilot = tmp_path / "edcopilot"
    custom_dir = edcopilot / "User custom files"
    custom_dir.mkdir(parents=True)
    working = edcopilot / "working"
    working.mkdir(parents=True)
    (working / "EDCoPilot.SpaceChatter.txt").write_text(
        "[example]\n"
        "[<stationname>] Tower to <callsign>, report inbound.\n"
        "[\\example]\n",
        encoding="utf-8",
    )

    # Runtime repository tracking the custom files, plus a bare origin remote.
    git(custom_dir, "init", "-q", "-b", "main")
    for key, value in (
        ("user.name", "Test User"),
        ("user.email", "test@example.com"),
        ("core.autocrlf", "false"),
        ("commit.gpgsign", "false"),
    ):
        git(custom_dir, "config", key, value)
    (custom_dir / "EDCoPilot.SpaceChatter.Custom.txt").write_bytes(
        b"previous live file\r\n"
    )
    (custom_dir / "EDCoPilot.SpeechExtensions.Custom.txt").write_text(
        "existing custom speech\n", encoding="utf-8"
    )
    git(custom_dir, "add", "-A")
    git(custom_dir, "commit", "-q", "-m", "initial custom files")
    remote = tmp_path / "runtime-remote.git"
    remote.mkdir(parents=True)
    git(remote, "init", "--bare", "-q")
    git(custom_dir, "remote", "add", "origin", str(remote))
    git(custom_dir, "push", "-q", "-u", "origin", "main")
    initial_head = git(custom_dir, "rev-parse", "HEAD").strip()

    monkeypatch.setenv("EDCSC_CONTENT_ROOT", str(content_root))
    monkeypatch.setenv("EDCSC_EDCOPILOT_ROOT", str(edcopilot))
    monkeypatch.delenv("EDCSC_STATE_DIR", raising=False)

    family = (
        content_root
        / "generated"
        / "EDCoPilot.SpaceChatter.Custom"
        / "Station-Chatter.txt"
    )
    live = custom_dir / "EDCoPilot.SpaceChatter.Custom.txt"

    # doctor: git-backed runtime folder reports OK with auto-commit on.
    assert cli.main(["doctor"]) == 0
    doctor_out = capsys.readouterr().out
    assert (
        f"OK   runtime repo: {custom_dir} "
        "(git repository; auto-commit on)" in doctor_out
    )

    for key, value in (
        ("total_conversations", "3"),
        ("min_turns", "2"),
        ("max_turns", "3"),
    ):
        assert cli.main(["rules", "set", key, value]) == 0
        capsys.readouterr()
    assert (
        cli.main(
            [
                "rules",
                "theme-add",
                "routine",
                "--description",
                "Routine arrivals and departures.",
                "--percent",
                "100",
            ]
        )
        == 0
    )
    capsys.readouterr()
    assert (
        cli.main(["rules", "list-set", "tone", "dry traffic control"]) == 0
    )
    capsys.readouterr()

    payload_path = write_payload(tmp_path / "payload.json", 0)
    assert cli.main(["write", "--payload", str(payload_path)]) == 0
    capsys.readouterr()
    assert cli.main(["validate"]) == 0
    capsys.readouterr()

    first_family_bytes = family.read_bytes()
    assert cli.main(["push", "--co-author", CO_AUTHOR]) == 0
    first_push_out = capsys.readouterr()
    first_head = git(custom_dir, "rev-parse", "HEAD").strip()
    first_short = git(custom_dir, "rev-parse", "--short", "HEAD").strip()
    assert first_push_out.out == (
        f"edcsc: pushed 3 conversation(s); runtime commit: {first_short}\n"
    )
    assert first_push_out.err == ""
    assert live.read_bytes() == first_family_bytes
    assert first_head != initial_head
    assert git(custom_dir, "log", "-1", "--format=%s").strip() == (
        RUNTIME_COMMIT_SUBJECT
    )
    message = git(custom_dir, "show", "-s", "--format=%B", "HEAD")
    assert message.startswith(
        f"{RUNTIME_COMMIT_SUBJECT}\n\nCo-authored-by: {CO_AUTHOR}"
    )
    assert [
        line
        for line in git(
            custom_dir, "show", "--name-only", "--format=", "HEAD"
        ).splitlines()
        if line.strip()
    ] == ["EDCoPilot.SpaceChatter.Custom.txt"]
    assert git(custom_dir, "status", "--porcelain", "--untracked-files=all") == ""
    assert not (custom_dir / "backups").exists()
    assert cli.main(["validate", "--live"]) == 0
    assert capsys.readouterr().err == ""
    assert cli.main(["status"]) == 0
    assert "live: identical to generated" in capsys.readouterr().out

    # The agent's post-push step delivers the runtime commit to origin.
    assert git(custom_dir, "rev-parse", "origin/main").strip() == initial_head
    git(custom_dir, "push", "-q", "origin", "main")
    assert git(remote, "rev-parse", "main").strip() == first_head

    # Second write + push creates a second runtime commit and pushes cleanly.
    payload_path = write_payload(tmp_path / "payload.json", 1)
    assert cli.main(["write", "--payload", str(payload_path)]) == 0
    capsys.readouterr()
    assert cli.main(["validate"]) == 0
    capsys.readouterr()
    second_family_bytes = family.read_bytes()
    assert second_family_bytes != first_family_bytes

    assert cli.main(["push", "--co-author", CO_AUTHOR]) == 0
    second_push_out = capsys.readouterr()
    second_head = git(custom_dir, "rev-parse", "HEAD").strip()
    second_short = git(custom_dir, "rev-parse", "--short", "HEAD").strip()
    assert second_push_out.out == (
        f"edcsc: pushed 3 conversation(s); runtime commit: {second_short}\n"
    )
    assert second_push_out.err == ""
    assert live.read_bytes() == second_family_bytes
    assert second_head != first_head
    assert git(custom_dir, "log", "-1", "--format=%s").strip() == (
        RUNTIME_COMMIT_SUBJECT
    )
    assert git(custom_dir, "rev-list", "--count", "HEAD").strip() == "3"
    assert git(custom_dir, "status", "--porcelain", "--untracked-files=all") == ""
    assert not (custom_dir / "backups").exists()
    assert cli.main(["validate", "--live"]) == 0
    assert capsys.readouterr().err == ""
    git(custom_dir, "push", "-q", "origin", "main")
    assert git(remote, "rev-parse", "main").strip() == second_head
    assert cli.main(["status"]) == 0
    assert "live: identical to generated" in capsys.readouterr().out
