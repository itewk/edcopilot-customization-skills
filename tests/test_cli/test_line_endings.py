"""validate-content must judge the payload's own endings, not a normalised copy.

The payload reader normalises CRLF to LF by default so writers don't double
endings; ``validate-content`` opts out so ``syntax.encoding`` can judge the
input the caller actually sent (rules/validation.py pins that invariant). These
tests mirror TestValidateContentLineEndings from the rules layer, but through
the CLI boundary: the reader must not silently rewrite the caller's endings.
"""

from __future__ import annotations

import json
import sys

from edcg import cli


def _run(argv, stdin=None):
    """Run the CLI in-process, optionally with *stdin* text."""
    if stdin is None:
        return cli.main(argv)

    class _Stdin:
        def read(self):
            return stdin

    original = sys.stdin
    sys.stdin = _Stdin()
    try:
        return cli.main(argv)
    finally:
        sys.stdin = original


def test_validate_content_via_cli_judges_crlf_payload_as_crlf(
    monkeypatch, tmp_path, capsys
):
    """A CRLF payload reaches the validator with CRLF intact: no finding."""
    monkeypatch.setenv("EDCG_CONTENT_DEFINITIONS_ROOT", str(tmp_path))
    systems = tmp_path / "systems"
    systems.mkdir(parents=True, exist_ok=True)
    (systems / "test-system.md").write_text("# Test System\n", encoding="utf-8")
    (systems / "test-system.rules.toml").write_text(
        '[system]\nnames = ["Test System"]\ndossier = "test-system.md"\n',
        encoding="utf-8",
    )

    block = (
        "<!-- provenance: tool=test model=test -->\r\n"
        "@SystemGreeting<~>Test System\r\n"
        "Welcome to the system, <Commander>.\r\n"
    )
    payload = json.dumps({"content": block, "system_name": "Test System"})

    code = _run(["validate-content"], stdin=payload)
    data = json.loads(capsys.readouterr().out)

    assert code in (0, 1)
    findings = [f for f in data["findings"] if f["rule"] == "syntax.encoding"]
    messages = [f["message"] for f in findings]
    assert not any("line ending is lf, expected crlf" in m for m in messages), messages


def test_validate_content_via_cli_judges_lf_payload_as_lf(monkeypatch, tmp_path, capsys):
    """An LF payload reaches the validator with LF intact: the finding fires."""
    monkeypatch.setenv("EDCG_CONTENT_DEFINITIONS_ROOT", str(tmp_path))
    systems = tmp_path / "systems"
    systems.mkdir(parents=True, exist_ok=True)
    (systems / "test-system.md").write_text("# Test System\n", encoding="utf-8")
    (systems / "test-system.rules.toml").write_text(
        '[system]\nnames = ["Test System"]\ndossier = "test-system.md"\n',
        encoding="utf-8",
    )

    block = (
        "<!-- provenance: tool=test model=test -->\n"
        "@SystemGreeting<~>Test System\n"
        "Welcome to the system, <Commander>.\n"
    )
    payload = json.dumps({"content": block, "system_name": "Test System"})

    code = _run(["validate-content"], stdin=payload)
    data = json.loads(capsys.readouterr().out)

    assert code in (0, 1)
    findings = [f for f in data["findings"] if f["rule"] == "syntax.encoding"]
    messages = [f["message"] for f in findings]
    assert any("line ending is lf, expected crlf" in m for m in messages), messages
