"""Tests for the doctor command.

The checks are exercised in-process with a temporary environment and the two
impure probes (package imports and git identity) patched, so the test does not
depend on the machine's installed packages or git configuration.
"""

from __future__ import annotations

import pytest

from edcg import cli
from edcg.cli import _git_binary as real_git_binary


@pytest.fixture(autouse=True)
def _doctor_environment(clean_env, monkeypatch, tmp_path):
    """Isolate a doctor test and patch its two impure probes.

    The shared isolation clears the configured roots and the journal override
    and moves to an empty working directory; the probes below are what makes a
    doctor run independent of this machine.
    """
    empty_home = tmp_path / "empty-home"
    empty_home.mkdir()
    monkeypatch.setattr(cli.Path, "home", lambda: empty_home)
    monkeypatch.setattr(cli, "_check_import", lambda module: (True, "importable"))
    monkeypatch.setattr(cli, "_git_binary", lambda: "git version 2.44.0")
    monkeypatch.setattr(
        cli, "_git_identity", lambda: ("Test User", "test@example.com")
    )
    return clean_env


def _lines(capsys):
    return capsys.readouterr().out.splitlines()


def _status(lines):
    return [line for line in lines if line.startswith(("OK", "FAIL"))]


def _fix_hint_names_both_roots(out):
    """True when a ``fix:`` line names both EDCG_EDCOPILOT_ROOT and roots.edcopilot.

    Checked against the hint lines alone: the diagnosis text of an old-meaning
    value also mentions both names, so a whole-output search would pass even
    where no fix hint was printed.
    """
    hints = [line for line in out.splitlines() if line.strip().startswith("fix:")]
    return any(
        "EDCG_EDCOPILOT_ROOT" in line and "roots.edcopilot" in line
        for line in hints
    )


def _journal_dir_with_logs(root):
    """A directory the journal probe accepts, plus one rotated log file."""
    journal_dir = root / "journal"
    journal_dir.mkdir()
    (journal_dir / "Journal.20240101.log").write_text(
        '{"timestamp": "2024-01-15T10:00:00Z", "event": "Docked"}\n',
        encoding="utf-8",
    )
    return journal_dir


def _healthy_edcopilot_root(root):
    """A healthy EDCoPilot root: the runtime folder carrying its derived
    "User custom files" child, which is what the resolver accepts."""
    runtime = root / "runtime"
    custom_files = runtime / "User custom files"
    custom_files.mkdir(parents=True)
    (custom_files / "EDCoPilot.SpeechExtensions.Custom.txt").write_text(
        "", encoding="utf-8"
    )
    return runtime


def test_doctor_passes_every_check(tmp_path, capsys, monkeypatch):
    runtime = _healthy_edcopilot_root(tmp_path)
    monkeypatch.setenv("EDCG_EDCOPILOT_ROOT", str(runtime))
    monkeypatch.setenv("EDCG_JOURNAL_DIR", str(_journal_dir_with_logs(tmp_path)))

    assert cli.main(["doctor"]) == 0
    lines = _status(_lines(capsys))
    assert len(lines) == 8
    assert all(line.startswith("OK") for line in lines)
    assert any("python:" in line for line in lines)
    assert any("git:" in line for line in lines)
    assert any("EDCoPilot root:" in line for line in lines)
    assert any("journal:" in line for line in lines)


def test_doctor_fails_on_an_old_python(monkeypatch, capsys):
    monkeypatch.setattr(cli, "_python_version", lambda: (3, 8))

    assert cli.main(["doctor"]) == 1
    lines = _lines(capsys)
    assert any(line.startswith("FAIL python:") for line in lines)
    assert any("install Python 3.14" in line for line in lines)


def test_doctor_reports_missing_packages_with_the_install_hint(monkeypatch, capsys):
    monkeypatch.setattr(
        cli,
        "_check_import",
        lambda module: (False, f"No module named {module!r}")
        if module == "httpx"
        else (True, "importable"),
    )

    assert cli.main(["doctor"]) == 1
    out = capsys.readouterr().out
    assert "FAIL httpx:" in out
    assert "fix: pip install httpx gitpython" in out


def test_doctor_fails_without_git_identity(monkeypatch, capsys):
    monkeypatch.setattr(cli, "_git_identity", lambda: (None, None))

    assert cli.main(["doctor"]) == 1
    out = capsys.readouterr().out
    assert "FAIL git identity:" in out
    assert "missing user.name, user.email" in out
    assert "git config --global user.name" in out


def test_doctor_reports_a_missing_git_binary_without_a_config_hint(
    monkeypatch, capsys
):
    """A missing binary is not a missing identity, so the hints must differ."""
    monkeypatch.setattr(cli, "_git_binary", lambda: None)

    assert cli.main(["doctor"]) == 1
    out = capsys.readouterr().out
    assert "FAIL git: git not found on PATH" in out
    assert "git config --global" not in out
    assert "FAIL git identity:" not in out


def test_git_binary_returns_none_when_git_is_not_installed(monkeypatch):
    def missing(*args, **kwargs):
        raise FileNotFoundError("git")

    monkeypatch.setattr(cli, "_git_binary", real_git_binary)
    monkeypatch.setattr(cli.subprocess, "run", missing)
    assert cli._git_binary() is None


def test_git_binary_reports_the_version(monkeypatch):
    class Result:
        returncode = 0
        stdout = "git version 2.44.0\n"

    monkeypatch.setattr(cli, "_git_binary", real_git_binary)
    monkeypatch.setattr(cli.subprocess, "run", lambda *args, **kwargs: Result())
    assert cli._git_binary() == "git version 2.44.0"


def test_doctor_names_a_stale_configured_edcopilot_root(tmp_path, capsys):
    missing = tmp_path / "gone"
    (tmp_path / cli.CONFIG_FILENAME).write_text(
        f'[roots]\nedcopilot = "{missing.as_posix()}"\n', encoding="utf-8"
    )

    assert cli.main(["doctor"]) == 1
    out = capsys.readouterr().out
    assert f"FAIL EDCoPilot root: configured path no longer exists: {missing}" in out
    assert "update roots.edcopilot" in out


def test_doctor_fails_when_the_edcopilot_root_is_unconfigured(tmp_path, capsys):
    (tmp_path / cli.CONFIG_FILENAME).write_text("[roots]\n", encoding="utf-8")

    assert cli.main(["doctor"]) == 1
    out = capsys.readouterr().out
    assert "FAIL EDCoPilot root: not configured" in out
    assert "set EDCG_EDCOPILOT_ROOT" in out


def test_doctor_first_run_shape_is_only_the_root_check(tmp_path, capsys, monkeypatch):
    """A fresh blank directory fails only the unconfigured EDCoPilot root."""
    monkeypatch.setenv("EDCG_JOURNAL_DIR", str(_journal_dir_with_logs(tmp_path)))

    assert cli.main(["doctor"]) == 1
    out = capsys.readouterr().out

    status = [line for line in out.splitlines() if line.startswith(("OK", "FAIL"))]
    failures = [line for line in status if line.startswith("FAIL")]
    assert len(status) == 8
    assert failures == [
        "FAIL EDCoPilot root: not configured (expected on first run)"
    ]
    assert "expected on first run" in out
    assert f"OK   content root: {tmp_path} (blank)" in out


def test_doctor_accepts_a_healthy_edcopilot_root_without_a_warning(
    tmp_path, capsys
):
    runtime = tmp_path / "runtime"
    custom_files = runtime / "User custom files"
    custom_files.mkdir(parents=True)
    (custom_files / "EDCoPilot.SpeechExtensions.Custom.txt").write_text(
        "", encoding="utf-8"
    )
    cli.os.environ["EDCG_EDCOPILOT_ROOT"] = str(runtime)

    assert cli.main(["doctor"]) == 0
    out = capsys.readouterr().out
    assert "WARN EDCoPilot root" not in out


def test_doctor_reports_a_healthy_derived_edcopilot_root(
    tmp_path, capsys, monkeypatch
):
    """A configured root with its custom-files child reports the derived folder."""
    runtime = tmp_path / "runtime"
    custom_files = runtime / "User custom files"
    custom_files.mkdir(parents=True)
    monkeypatch.setenv("EDCG_EDCOPILOT_ROOT", str(runtime))

    assert cli.main(["doctor"]) == 0
    out = capsys.readouterr().out
    assert f"OK   EDCoPilot root: {custom_files} (source: env)" in out
    assert "WARN EDCoPilot root" not in out


def test_doctor_fails_when_the_user_custom_files_child_is_missing(
    tmp_path, capsys, monkeypatch
):
    """A configured root without its custom-files child fails naming the child."""
    runtime = tmp_path / "runtime"
    runtime.mkdir()
    expected = runtime / "User custom files"
    monkeypatch.setenv("EDCG_EDCOPILOT_ROOT", str(runtime))

    assert cli.main(["doctor"]) == 1
    out = capsys.readouterr().out
    assert f"FAIL EDCoPilot root: expected folder does not exist: {expected}" in out
    assert _fix_hint_names_both_roots(out)
    assert "WARN EDCoPilot root" not in out


def test_doctor_fails_on_a_v1_layout_root(tmp_path, capsys, monkeypatch):
    """The pre-2.0 top-level systems/ + phrases/ root is refused with hints."""
    (tmp_path / "systems").mkdir()
    (tmp_path / "phrases").mkdir()

    assert cli.main(["doctor"]) == 1
    out = capsys.readouterr().out
    assert "FAIL content root: v1 layout detected" in out
    assert "git mv systems context/systems" in out
    assert "git mv phrases context/npc-phrases" in out


def test_doctor_reports_a_v1_layout_from_either_old_directory(
    tmp_path, capsys, monkeypatch
):
    """One top-level design directory is enough to mark the root as v1."""
    (tmp_path / "phrases").mkdir()

    assert cli.main(["doctor"]) == 1
    out = capsys.readouterr().out
    assert "FAIL content root: v1 layout detected" in out


def test_doctor_fails_on_an_old_meaning_edcopilot_root(
    tmp_path, capsys, monkeypatch
):
    """A value naming the custom-files folder itself fails with the diagnosis."""
    custom_files = tmp_path / "User custom files"
    custom_files.mkdir()
    monkeypatch.setenv("EDCG_EDCOPILOT_ROOT", str(custom_files))

    assert cli.main(["doctor"]) == 1
    out = capsys.readouterr().out
    assert "FAIL EDCoPilot root:" in out
    assert "names the custom-files folder itself" in out
    assert "must name EDCoPilot's root" in out
    assert _fix_hint_names_both_roots(out)


def test_doctor_fails_on_a_config_source_root_missing_the_child(
    tmp_path, capsys
):
    """The missing-child FAIL arrives via roots.edcopilot, not the env var."""
    runtime = tmp_path / "runtime"
    runtime.mkdir()
    expected = runtime / "User custom files"
    (tmp_path / cli.CONFIG_FILENAME).write_text(
        f'[roots]\nedcopilot = "{runtime.as_posix()}"\n', encoding="utf-8"
    )

    assert cli.main(["doctor"]) == 1
    out = capsys.readouterr().out
    assert f"FAIL EDCoPilot root: expected folder does not exist: {expected}" in out
    assert _fix_hint_names_both_roots(out)
    assert "WARN EDCoPilot root" not in out


def test_doctor_reports_an_unusable_content_root(monkeypatch, tmp_path, capsys):
    missing = tmp_path / "missing-content"
    monkeypatch.setenv("EDCG_CONTENT_DEFINITIONS_ROOT", str(missing))

    assert cli.main(["doctor"]) == 1
    out = capsys.readouterr().out
    assert f"FAIL content root:" in out
    assert str(missing) in out
    assert "FAIL EDCoPilot root: content root unavailable" in out


def test_doctor_journal_warn_when_not_found(tmp_path, capsys, monkeypatch):
    """No journal anywhere is a WARN and never changes doctor's exit status.

    The autouse fixture already points Path.home at an empty directory and
    clears EDCG_JOURNAL_DIR, so this is deterministic on any machine.
    """
    monkeypatch.setenv("EDCG_EDCOPILOT_ROOT", str(_healthy_edcopilot_root(tmp_path)))

    assert cli.main(["doctor"]) == 0
    out = capsys.readouterr().out
    assert "WARN journal: not found" in out
    assert "OK   journal:" not in out


def test_doctor_journal_ok_when_dir_has_logs(tmp_path, capsys, monkeypatch):
    """A valid override yields an OK line naming the resolved journal path."""
    journal_dir = _journal_dir_with_logs(tmp_path)
    monkeypatch.setenv("EDCG_EDCOPILOT_ROOT", str(_healthy_edcopilot_root(tmp_path)))
    monkeypatch.setenv("EDCG_JOURNAL_DIR", str(journal_dir))

    assert cli.main(["doctor"]) == 0
    out = capsys.readouterr().out
    assert f"OK   journal: {journal_dir}" in out
    assert "WARN journal:" not in out


def test_doctor_warns_once_when_the_commander_name_is_absent(
    tmp_path, capsys, monkeypatch
):
    """An unset [commander] name is one WARN line and never changes exit status."""
    monkeypatch.setenv("EDCG_EDCOPILOT_ROOT", str(_healthy_edcopilot_root(tmp_path)))

    assert cli.main(["doctor"]) == 0
    out = capsys.readouterr().out
    assert out.count("WARN commander:") == 1
    assert (
        "WARN commander: not configured - set [commander] name in the config file"
        in out
    )


def test_doctor_does_not_warn_when_the_commander_name_is_configured(
    tmp_path, capsys, monkeypatch
):
    """A configured [commander] name silences the WARN line."""
    runtime = _healthy_edcopilot_root(tmp_path)
    (tmp_path / cli.CONFIG_FILENAME).write_text(
        '[commander]\nname = "CMDR Skyrunner42"\n', encoding="utf-8"
    )
    monkeypatch.setenv("EDCG_EDCOPILOT_ROOT", str(runtime))

    assert cli.main(["doctor"]) == 0
    out = capsys.readouterr().out
    assert "WARN commander" not in out
