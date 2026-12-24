"""Hermetic tests for the rules state file and the ``rules`` CLI.

Every environment case goes through monkeypatch: the ``clean_env`` fixture
clears this skill's EDCPH_* overrides, and each test pins
``EDCPH_CONTENT_ROOT`` to a tmp directory, so the rules file (which lives in
``<content_root>/context/npc-phrases/``) never lands in a real EDCoPilot
folder or the developer's working directory. The schema pinned here is
exactly the eight keys of ``assets/rules-example.json``:

    target_total, target_overrides, include_original, themes, references,
    lore, filters, content_limits

``target_overrides`` is the per-family count list: an ordered list of
``{"pattern": str, "count": int}`` objects whose order is precedence. A file
without the key loads with ``target_overrides == []`` and behaves exactly as
the pre-1.1 schema did. A file written before 1.1.0 may carry ``managed_tags``,
``pools``, or ``pool_provenance`` keys; none is a schema key anymore (scoping
is intrinsic, and the custom-token variety mechanism is descoped), so those
keys load through the unknown-key tolerance and drop out on the next save —
no migration code.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from edcph import cli
from edcph.state import rules as rules_state
from edcph.state.rules import Rules, RulesError, load_rules, save_rules

# The schema's key order, exactly as the brief and rules-example.json pin it.
SCHEMA_KEYS = [
    "target_total",
    "target_overrides",
    "include_original",
    "themes",
    "references",
    "lore",
    "filters",
    "content_limits",
]

RULES_FILE_NAME = "edcopilot-canned-phrases.rules.json"


def pinned_state(clean_env, monkeypatch):
    """Point EDCPH_CONTENT_ROOT at a tmp dir; return its rules-file path.

    The rules file lives in ``<content_root>/context/npc-phrases/``, so
    pinning the content root keeps every test off the developer's real
    folders. The directory is created here so tests that write the rules
    file directly (rather than through the CLI) have a home for it.
    """
    content = clean_env / "content"
    (content / "context" / "npc-phrases").mkdir(parents=True)
    monkeypatch.setenv("EDCPH_CONTENT_ROOT", str(content))
    return content / "context" / "npc-phrases" / RULES_FILE_NAME


# ---------------------------------------------------------------------------
# edcph.state.rules: load_rules
# ---------------------------------------------------------------------------


def test_load_missing_file_returns_defaults(tmp_path):
    """Review Focus #5: a missing rules file means defaults, not an error."""
    rules = load_rules(tmp_path / "no-such.rules.json")
    assert rules.target_total is None
    assert rules.target_overrides == []
    assert rules.include_original is True
    assert rules.themes == []
    assert rules.references == []
    assert rules.lore == []
    assert rules.filters == []
    assert rules.content_limits == ""
    # The descoped custom-token variety keys are gone from the schema.
    assert not hasattr(rules, "pools")
    assert not hasattr(rules, "pool_provenance")


def test_load_corrupt_file_raises_rules_error(tmp_path):
    """Corrupt JSON raises RulesError naming the path and the parse error.

    The exception message carries the diagnosis; no traceback escapes to the
    caller — ``pytest.raises`` seeing RulesError (not JSONDecodeError) is the
    assertion that matters.
    """
    path = tmp_path / RULES_FILE_NAME
    path.write_text("{not json at all", encoding="utf-8")

    with pytest.raises(RulesError) as raised:
        load_rules(path)
    message = str(raised.value)
    assert str(path) in message, "the diagnosis must name the file"
    assert "line 1" in message, "the diagnosis must carry the parse error"


def test_load_rejects_non_object_top_level(tmp_path):
    """A JSON array or scalar top level is corrupt state, not a crash."""
    path = tmp_path / RULES_FILE_NAME
    path.write_text("[1, 2, 3]", encoding="utf-8")
    with pytest.raises(RulesError) as raised:
        load_rules(path)
    assert str(path) in str(raised.value)


def test_load_rejects_wrong_value_types(tmp_path):
    """A known key holding the wrong type is corrupt state with a diagnosis."""
    path = tmp_path / RULES_FILE_NAME
    path.write_text(
        json.dumps({"target_total": "five", "themes": "not-a-list"}),
        encoding="utf-8",
    )
    with pytest.raises(RulesError) as raised:
        load_rules(path)
    message = str(raised.value)
    assert str(path) in message
    assert "target_total" in message


def test_load_tolerates_missing_keys_with_defaults(tmp_path):
    """A hand-edited file may omit keys; the missing ones take defaults."""
    path = tmp_path / RULES_FILE_NAME
    path.write_text(json.dumps({"target_total": 3}), encoding="utf-8")
    rules = load_rules(path)
    assert rules.target_total == 3
    assert rules.include_original is True
    assert not hasattr(rules, "pools")


# ---------------------------------------------------------------------------
# target_overrides: the key added in 1.1.0
# ---------------------------------------------------------------------------


def legacy_document(**overrides) -> str:
    """A pre-1.1 rules document: the legacy keys, no target_overrides.

    It carries ``managed_tags``, ``pools``, and ``pool_provenance`` — keys
    that no longer exist in the 1.1.0 schema — so this fixture doubles as
    coverage for the unknown-key tolerance: the keys load, are ignored, and
    drop on the next save.
    """
    document = {
        "target_total": 5,
        "include_original": True,
        "themes": ["war"],
        "references": [],
        "lore": [],
        "filters": [],
        "content_limits": "SFW",
        "pools": {"SomewhereSpecial": ["place1"]},
        "pool_provenance": {"SomewhereSpecial": "auto"},
        "managed_tags": ["user"],
    }
    document.update(overrides)
    return json.dumps(document)


def test_legacy_ten_key_document_loads_with_empty_overrides(tmp_path):
    """Backward compatibility: a 1.0.0 file loads, overrides default to [].

    The resolver then behaves exactly as the pre-1.1 validator did: every tag
    resolves to ``target_total``, and no pattern is ever reported as matched.
    """
    path = tmp_path / RULES_FILE_NAME
    path.write_text(legacy_document(), encoding="utf-8")
    rules = load_rules(path)

    assert rules.target_overrides == []
    assert rules.target_total == 5
    assert rules.matched_override("CruiseLinerSCPatrol") is None
    assert rules.effective_target("CruiseLinerSCPatrol") == 5
    assert rules.effective_target("AnythingAtAll") == 5


def test_legacy_document_still_validates_the_same_way(tmp_path):
    """A corrupt legacy key is diagnosed exactly as before the new key existed."""
    path = tmp_path / RULES_FILE_NAME
    path.write_text(legacy_document(target_total="five"), encoding="utf-8")
    with pytest.raises(RulesError) as raised:
        load_rules(path)
    message = str(raised.value)
    assert str(path) in message
    assert "target_total" in message


def test_stale_managed_tags_key_loads_and_drops_on_save(tmp_path):
    """Invariant: a pre-1.1.0 file's ``managed_tags`` (and the descoped
    ``pools``/``pool_provenance``) load via the unknown-key tolerance and
    drop out on the next save — no migration code, no diagnosis, no data
    loss for the schema keys."""
    path = tmp_path / RULES_FILE_NAME
    document = json.loads(legacy_document())
    assert document["managed_tags"] == ["user"], "the fixture carries the stale key"
    path.write_text(json.dumps(document), encoding="utf-8")

    rules = load_rules(path)
    assert not hasattr(rules, "managed_tags"), "the key is not part of the schema"
    assert not hasattr(rules, "pools"), "the key is not part of the schema"
    assert not hasattr(rules, "pool_provenance"), "the key is not part of the schema"
    # The rest of the document survived the load untouched.
    assert rules.target_total == 5

    save_rules(path, rules)
    keys = json.loads(
        path.read_text(encoding="utf-8"),
        object_pairs_hook=lambda pairs: [k for k, _ in pairs],
    )
    assert "managed_tags" not in keys
    assert "pools" not in keys
    assert "pool_provenance" not in keys
    assert keys == SCHEMA_KEYS


@pytest.mark.parametrize(
    "value",
    [
        "not-a-list",
        {"pattern": "Cruise*", "count": 5},
        [{"count": 5}],  # missing pattern
        [{"pattern": ""}],  # empty pattern, missing count
        [{"pattern": "   ", "count": 5}],  # whitespace-only pattern
        [{"pattern": 5, "count": 5}],  # non-string pattern
        [{"pattern": None, "count": 5}],
        [{"pattern": "Cruise*", "count": -1}],  # negative count
        [{"pattern": "Cruise*", "count": True}],  # bool is not an int here
        [{"pattern": "Cruise*", "count": "5"}],  # string count
        [{"pattern": "Cruise*", "count": 1.5}],  # float count
        ["Cruise*"],  # entry is not an object
    ],
)
def test_load_rejects_malformed_target_overrides(tmp_path, value):
    """Every malformed shape is a RulesError naming the path and the key."""
    path = tmp_path / RULES_FILE_NAME
    path.write_text(json.dumps({"target_overrides": value}), encoding="utf-8")
    with pytest.raises(RulesError) as raised:
        load_rules(path)
    message = str(raised.value)
    assert str(path) in message
    assert "target_overrides" in message


def test_load_accepts_valid_target_overrides(tmp_path):
    """A well-formed override list loads with its order intact."""
    path = tmp_path / RULES_FILE_NAME
    path.write_text(
        json.dumps(
            {
                "target_total": 20,
                "target_overrides": [
                    {"pattern": "CruiseLinerSCPatrol*", "count": 50},
                    {"pattern": "PassengerLinerPassthrough*", "count": 50},
                ],
            }
        ),
        encoding="utf-8",
    )
    rules = load_rules(path)
    assert rules.target_overrides == [
        {"pattern": "CruiseLinerSCPatrol*", "count": 50},
        {"pattern": "PassengerLinerPassthrough*", "count": 50},
    ]


def test_save_roundtrips_target_overrides(tmp_path):
    """save_rules emits the key in the schema position; load reads it back."""
    path = tmp_path / RULES_FILE_NAME
    rules = Rules(
        target_total=20,
        target_overrides=[{"pattern": "Cruise*", "count": 50}],
    )
    save_rules(path, rules)
    assert load_rules(path) == rules
    written = path.read_text(encoding="utf-8")
    keys = json.loads(written, object_pairs_hook=lambda pairs: [k for k, _ in pairs])
    assert keys == SCHEMA_KEYS
    assert keys.index("target_overrides") == keys.index("target_total") + 1


# ---------------------------------------------------------------------------
# Rules.effective_target / Rules.matched_override: the one resolver
# ---------------------------------------------------------------------------


def overrides(*pairs) -> list[dict]:
    """The override list as a fresh list of fresh dicts."""
    return [{"pattern": pattern, "count": count} for pattern, count in pairs]


def test_resolver_no_overrides_falls_back_to_target_total():
    rules = Rules(target_total=7)
    assert rules.effective_target("CruiseLinerSCPatrol") == 7
    assert rules.matched_override("CruiseLinerSCPatrol") is None


def test_resolver_first_matching_pattern_wins():
    """Order is precedence: the first pattern that globs the tag decides."""
    rules = Rules(
        target_total=20,
        target_overrides=overrides(("Cruise*", 50), ("CruiseLinerSC*", 30)),
    )
    assert rules.effective_target("CruiseLinerSCPatrol") == 50
    assert rules.matched_override("CruiseLinerSCPatrol") == "Cruise*"


def test_resolver_unmatched_tag_falls_back_to_target_total():
    rules = Rules(target_total=20, target_overrides=overrides(("Cruise*", 50)))
    assert rules.effective_target("DockingChatter") == 20
    assert rules.matched_override("DockingChatter") is None


def test_resolver_null_default_with_overrides_checks_only_overridden_tags():
    """target_total null + overrides: only the overridden families resolve."""
    rules = Rules(target_total=None, target_overrides=overrides(("Cruise*", 50)))
    assert rules.effective_target("CruiseLinerSCPatrol") == 50
    assert rules.matched_override("CruiseLinerSCPatrol") == "Cruise*"
    assert rules.effective_target("DockingChatter") is None
    assert rules.matched_override("DockingChatter") is None


def test_resolver_matching_is_case_insensitive():
    """Both sides are lowercased before fnmatchcase, so case never matters."""
    rules = Rules(
        target_total=1,
        target_overrides=overrides(("cruiseliner*", 50), ("CRUISE*", 40)),
    )
    assert rules.effective_target("CruiseLinerSCPatrol") == 50
    assert rules.effective_target("CRUISELINERSCPATROL") == 50
    assert rules.effective_target("cruiseliner") == 50
    # The reported pattern is the one that matched, verbatim as stored.
    assert rules.matched_override("CruiseLinerSCPatrol") == "cruiseliner*"


def test_resolver_uses_fnmatch_glob_syntax():
    """``*``, ``?`` and ``[seq]`` are the pattern language."""
    rules = Rules(
        target_overrides=overrides(("Passenger?iner*", 50), ("Docking[ab]*", 30)),
    )
    assert rules.effective_target("PassengerLinerPassthrough") == 50
    assert rules.effective_target("DockingAlpha") == 30
    assert rules.effective_target("DockingBravo") == 30
    assert rules.effective_target("DockingCharlie") is None


# ---------------------------------------------------------------------------
# edcph.state.rules: save_rules
# ---------------------------------------------------------------------------


def test_save_load_roundtrip(tmp_path):
    path = tmp_path / RULES_FILE_NAME
    rules = Rules(
        target_total=5,
        include_original=False,
        themes=["war", "peace"],
        references=["sol"],
        lore=["jacqui"],
        filters=["pg"],
        content_limits="SFW",
    )
    save_rules(path, rules)
    assert load_rules(path) == rules


def test_save_is_atomic_and_utf8_no_bom(tmp_path, monkeypatch):
    """The file is UTF-8 without BOM, LF-only, and never half-written.

    Atomicity is verified by injecting a failure into the replace step: the
    previous file must survive intact, because save writes a temp file and
    only then moves it into place.
    """
    path = tmp_path / RULES_FILE_NAME
    save_rules(path, Rules(target_total=1))

    raw = path.read_bytes()
    assert not raw.startswith(b"\xef\xbb\xbf"), "no BOM may precede the JSON"
    assert b"\r\n" not in raw, "the rules file must stay LF-only"
    assert json.loads(raw.decode("utf-8"))["target_total"] == 1
    # The temp file was moved into place: nothing is left behind.
    assert [p.name for p in path.parent.iterdir()] == [RULES_FILE_NAME]

    def boom(*args):
        raise OSError("replace failed")

    monkeypatch.setattr(rules_state.os, "replace", boom)
    with pytest.raises(OSError):
        save_rules(path, Rules(target_total=99))
    # The original file survived the failed save untouched.
    assert load_rules(path).target_total == 1


def test_save_stable_key_order(tmp_path):
    """The written JSON carries the schema's key order, every save."""
    path = tmp_path / RULES_FILE_NAME
    rules = Rules(
        target_total=5,
        include_original=False,
        themes=["a"],
        references=["r"],
        lore=["l"],
        filters=["f"],
        content_limits="SFW",
    )
    for _ in range(2):
        save_rules(path, rules)
        written = path.read_text(encoding="utf-8")
        keys = json.loads(written, object_pairs_hook=lambda pairs: [k for k, _ in pairs])
        assert keys == SCHEMA_KEYS


def test_save_creates_missing_parent(tmp_path):
    """A state dir that does not exist yet is created on save."""
    path = tmp_path / "nested" / "state" / RULES_FILE_NAME
    save_rules(path, Rules(target_total=2))
    assert load_rules(path).target_total == 2


# ---------------------------------------------------------------------------
# edcph rules CLI
# ---------------------------------------------------------------------------


def test_rules_show_defaults_when_no_state(clean_env, monkeypatch, capsys):
    """``rules show`` prints the eight-key schema with its defaults."""
    pinned_state(clean_env, monkeypatch)

    assert cli.main(["rules", "show"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert list(data) == SCHEMA_KEYS
    assert data == {
        "target_total": None,
        "target_overrides": [],
        "include_original": True,
        "themes": [],
        "references": [],
        "lore": [],
        "filters": [],
        "content_limits": "",
    }


def test_set_target_total_parses_int(clean_env, monkeypatch, capsys):
    path = pinned_state(clean_env, monkeypatch)

    assert cli.main(["rules", "set", "target_total", "7"]) == 0
    assert load_rules(path).target_total == 7
    # The value persists across processes: the file is the state.
    assert json.loads(path.read_text(encoding="utf-8"))["target_total"] == 7


def test_rules_cli_creates_missing_phrases_dir(clean_env, monkeypatch):
    """The writer creates the ``context/npc-phrases/`` directory on first save.

    A content root with no rules directory yet is the normal first-run state;
    the atomic write mkdirs its parents, exactly as it once did for the
    state directory.
    """
    content = clean_env / "content"
    monkeypatch.setenv("EDCPH_CONTENT_ROOT", str(content))
    assert not (content / "context" / "npc-phrases").exists()

    assert cli.main(["rules", "set", "target_total", "3"]) == 0
    path = content / "context" / "npc-phrases" / RULES_FILE_NAME
    assert path.is_file()
    assert load_rules(path).target_total == 3


def test_set_target_total_rejects_non_int(clean_env, monkeypatch, capsys):
    pinned_state(clean_env, monkeypatch)

    assert cli.main(["rules", "set", "target_total", "seven"]) == 2
    captured = capsys.readouterr()
    assert captured.err.strip(), "a rejected value must say something on stderr"
    assert "target_total" in captured.err
    assert captured.out == "", "stdout must stay empty for a usage error"


def test_set_target_total_rejects_negative(clean_env, monkeypatch, capsys):
    """F-5: a negative target_total is a diagnosed refusal (exit 1), not a
    silent disable of the count check."""
    path = pinned_state(clean_env, monkeypatch)

    assert cli.main(["rules", "set", "target_total", "-5"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert any(ln.startswith("error:") for ln in captured.err.splitlines())
    assert any(ln.startswith("fix:") for ln in captured.err.splitlines())
    # The state file was not written: the value stayed at its default.
    assert load_rules(path).target_total is None


def test_set_target_total_rejects_underscore_and_padding(clean_env, monkeypatch, capsys):
    """F-5: int() would accept "1_000" and " 5 "; the strict pattern will not."""
    pinned_state(clean_env, monkeypatch)

    assert cli.main(["rules", "set", "target_total", "1_000"]) == 2
    capsys.readouterr()
    assert cli.main(["rules", "set", "target_total", " 5 "]) == 2


def test_set_target_total_save_oserror_is_diagnosed(clean_env, monkeypatch, capsys):
    """F-5: an OSError from save_rules (unwritable state dir) becomes a
    diagnosed refusal, never a traceback."""
    pinned_state(clean_env, monkeypatch)

    def boom(*args):
        raise OSError("state dir is not writable")

    monkeypatch.setattr(cli, "save_rules", boom)
    assert cli.main(["rules", "set", "target_total", "5"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert any(ln.startswith("error:") for ln in captured.err.splitlines())
    assert "Traceback" not in captured.err


def test_load_rules_tolerates_bom(tmp_path):
    """F-4 ruling: every read is utf-8-sig, so a BOM'd state file loads
    instead of being diagnosed as corrupt."""
    path = tmp_path / RULES_FILE_NAME
    path.write_bytes(b"\xef\xbb\xbf" + json.dumps({"target_total": 3}).encode("utf-8"))
    assert load_rules(path).target_total == 3


def test_set_include_original_parses_bool(clean_env, monkeypatch, capsys):
    path = pinned_state(clean_env, monkeypatch)

    assert cli.main(["rules", "set", "include_original", "false"]) == 0
    assert load_rules(path).include_original is False
    assert cli.main(["rules", "set", "include_original", "TRUE"]) == 0
    assert load_rules(path).include_original is True
    assert cli.main(["rules", "set", "include_original", "0"]) == 0
    assert load_rules(path).include_original is False


def test_set_include_original_rejects_non_bool(clean_env, monkeypatch, capsys):
    pinned_state(clean_env, monkeypatch)

    assert cli.main(["rules", "set", "include_original", "yes"]) == 2
    captured = capsys.readouterr()
    assert "include_original" in captured.err
    assert captured.out == ""


def test_set_unknown_key_rejected(clean_env, monkeypatch, capsys):
    pinned_state(clean_env, monkeypatch)

    assert cli.main(["rules", "set", "targest_total", "5"]) == 2
    captured = capsys.readouterr()
    assert "targest_total" in captured.err
    assert captured.out == ""


def test_set_managed_tags_is_now_an_unknown_key(clean_env, monkeypatch, capsys):
    """1.1.0: ``managed_tags`` is no longer a schema key — scoping is
    intrinsic — so ``rules set managed_tags`` is a usage error (exit 2)
    naming the key, exactly like any other unknown key."""
    pinned_state(clean_env, monkeypatch)

    assert cli.main(["rules", "set", "managed_tags", "Foo"]) == 2
    captured = capsys.readouterr()
    assert "managed_tags" in captured.err
    assert captured.out == ""


def test_set_list_and_string_keys(clean_env, monkeypatch, capsys):
    """List keys take comma-separated values; content_limits takes a string."""
    path = pinned_state(clean_env, monkeypatch)

    assert cli.main(["rules", "set", "themes", "war, peace ,"]) == 0
    assert cli.main(["rules", "set", "filters", "pg"]) == 0
    assert cli.main(["rules", "set", "content_limits", "SFW only"]) == 0
    rules = load_rules(path)
    assert rules.themes == ["war", "peace"]
    assert rules.filters == ["pg"]
    assert rules.content_limits == "SFW only"


def test_set_pool_keys_are_now_unknown_keys(clean_env, monkeypatch, capsys):
    """1.1.0 descope: ``pools``/``pool_provenance`` are no longer schema
    keys, so ``rules set`` refuses them as unknown keys (exit 2), exactly
    like any other unknown key."""
    pinned_state(clean_env, monkeypatch)

    assert cli.main(["rules", "set", "pools", "{}"]) == 2
    captured = capsys.readouterr()
    assert "pools" in captured.err
    assert captured.out == ""

    assert cli.main(["rules", "set", "pool_provenance", "{}"]) == 2
    captured = capsys.readouterr()
    assert "pool_provenance" in captured.err
    assert captured.out == ""


def test_pool_subcommands_are_gone(clean_env, monkeypatch, capsys):
    """The descoped ``pool-add``/``pool-remove``/``pools`` subcommands are
    no longer registered: argparse rejects them as invalid choices
    (SystemExit 2, empty stdout)."""
    pinned_state(clean_env, monkeypatch)

    for argv in (
        ["rules", "pool-add", "PlacePool", "a"],
        ["rules", "pool-remove", "PlacePool", "a"],
        ["rules", "pools"],
    ):
        with pytest.raises(SystemExit) as raised:
            cli.main(argv)
        assert raised.value.code == 2
        captured = capsys.readouterr()
        assert captured.out == ""
        assert captured.err.strip()


# ---------------------------------------------------------------------------
# rules target-add / target-remove / targets
# ---------------------------------------------------------------------------


def test_target_add_appends_in_order(clean_env, monkeypatch):
    path = pinned_state(clean_env, monkeypatch)

    assert cli.main(["rules", "target-add", "CruiseLinerSCPatrol*", "50"]) == 0
    assert cli.main(["rules", "target-add", "PassengerLinerPassthrough*", "50"]) == 0
    assert load_rules(path).target_overrides == [
        {"pattern": "CruiseLinerSCPatrol*", "count": 50},
        {"pattern": "PassengerLinerPassthrough*", "count": 50},
    ]
    # The default is untouched by the overrides.
    assert load_rules(path).target_total is None


def test_target_add_updates_an_existing_pattern_in_place(clean_env, monkeypatch):
    """Re-adding the same pattern string replaces its count, keeping position."""
    path = pinned_state(clean_env, monkeypatch)

    assert cli.main(["rules", "target-add", "A*", "10"]) == 0
    assert cli.main(["rules", "target-add", "B*", "20"]) == 0
    assert cli.main(["rules", "target-add", "C*", "30"]) == 0
    assert cli.main(["rules", "target-add", "A*", "99"]) == 0
    assert load_rules(path).target_overrides == [
        {"pattern": "A*", "count": 99},
        {"pattern": "B*", "count": 20},
        {"pattern": "C*", "count": 30},
    ]


def test_target_add_persists_across_reload(clean_env, monkeypatch):
    """The overrides are the state: a fresh load reads them back."""
    path = pinned_state(clean_env, monkeypatch)

    assert cli.main(["rules", "target-add", "CruiseLinerSCPatrol*", "50"]) == 0
    rules = load_rules(path)
    assert rules.effective_target("CruiseLinerSCPatrolAlpha") == 50
    assert rules.matched_override("CruiseLinerSCPatrolAlpha") == "CruiseLinerSCPatrol*"
    assert rules.effective_target("DockingChatter") is None


def test_target_add_accepts_zero(clean_env, monkeypatch):
    """Zero is a non-negative int: it means "never check this family"."""
    path = pinned_state(clean_env, monkeypatch)

    assert cli.main(["rules", "target-add", "Cruise*", "0"]) == 0
    assert load_rules(path).target_overrides == [{"pattern": "Cruise*", "count": 0}]


def test_target_add_rejects_negative_count(clean_env, monkeypatch, capsys):
    """F-5 parity: a negative count is a diagnosed refusal (exit 1)."""
    path = pinned_state(clean_env, monkeypatch)

    assert cli.main(["rules", "target-add", "Cruise*", "-5"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert any(ln.startswith("error:") for ln in captured.err.splitlines())
    assert any(ln.startswith("fix:") for ln in captured.err.splitlines())
    # Nothing was written: the state stays at its default.
    assert load_rules(path).target_overrides == []


def test_target_add_rejects_malformed_count(clean_env, monkeypatch, capsys):
    """The same strict rule as target_total: bare ``\\d+`` only (exit 2)."""
    pinned_state(clean_env, monkeypatch)

    for value in ("five", "1_000", " 5 ", "+5", "5.0", ""):
        assert cli.main(["rules", "target-add", "Cruise*", value]) == 2
        captured = capsys.readouterr()
        assert captured.out == "", f"stdout must stay empty for {value!r}"


def test_target_add_rejects_blank_pattern(clean_env, monkeypatch, capsys):
    """An empty or whitespace-only pattern is a usage error (exit 2)."""
    path = pinned_state(clean_env, monkeypatch)

    assert cli.main(["rules", "target-add", "", "5"]) == 2
    assert cli.main(["rules", "target-add", "   ", "5"]) == 2
    captured = capsys.readouterr()
    assert captured.err.strip()
    assert captured.out == ""
    assert load_rules(path).target_overrides == []


def test_target_remove_drops_by_exact_pattern(clean_env, monkeypatch):
    path = pinned_state(clean_env, monkeypatch)

    assert cli.main(["rules", "target-add", "A*", "10"]) == 0
    assert cli.main(["rules", "target-add", "B*", "20"]) == 0
    assert cli.main(["rules", "target-remove", "A*"]) == 0
    assert load_rules(path).target_overrides == [{"pattern": "B*", "count": 20}]


def test_target_remove_unknown_pattern_is_usage_error(clean_env, monkeypatch, capsys):
    """A missing entry is a usage error naming it (exit 2)."""
    pinned_state(clean_env, monkeypatch)

    assert cli.main(["rules", "target-remove", "NoSuchPattern*"]) == 2
    captured = capsys.readouterr()
    assert "NoSuchPattern*" in captured.err
    assert captured.out == ""


def test_targets_inventory_is_parseable(clean_env, monkeypatch, capsys):
    pinned_state(clean_env, monkeypatch)

    assert cli.main(["rules", "target-add", "CruiseLinerSCPatrol*", "50"]) == 0
    assert cli.main(["rules", "target-add", "PassengerLinerPassthrough*", "50"]) == 0

    assert cli.main(["rules", "targets"]) == 0
    inventory = json.loads(capsys.readouterr().out)
    assert inventory == [
        {"pattern": "CruiseLinerSCPatrol*", "count": 50},
        {"pattern": "PassengerLinerPassthrough*", "count": 50},
    ]


def test_targets_inventory_is_stable_across_saves(clean_env, monkeypatch, capsys):
    """The same overrides print the same JSON, every time."""
    path = pinned_state(clean_env, monkeypatch)
    assert cli.main(["rules", "target-add", "Cruise*", "50"]) == 0

    first = cli.main(["rules", "targets"])
    out_first = capsys.readouterr().out
    assert first == 0
    assert cli.main(["rules", "targets"]) == 0
    assert capsys.readouterr().out == out_first
    assert json.loads(out_first) == load_rules(path).target_overrides
    assert json.loads(out_first)[0]["pattern"] == "Cruise*"


def test_set_target_overrides_is_refused_with_guidance(clean_env, monkeypatch, capsys):
    """target_overrides is edited through the three subcommands, never set."""
    pinned_state(clean_env, monkeypatch)

    assert cli.main(["rules", "set", "target_overrides", "[]"]) == 2
    captured = capsys.readouterr()
    assert "target-add" in captured.err
    assert captured.out == ""


def test_target_overrides_survive_other_rules_edits(clean_env, monkeypatch):
    """A read-modify-write of another key keeps the overrides intact."""
    path = pinned_state(clean_env, monkeypatch)

    assert cli.main(["rules", "target-add", "Cruise*", "50"]) == 0
    assert cli.main(["rules", "set", "target_total", "20"]) == 0
    assert cli.main(["rules", "set", "filters", "pg"]) == 0
    rules = load_rules(path)
    assert rules.target_overrides == [{"pattern": "Cruise*", "count": 50}]
    assert rules.target_total == 20
    assert rules.filters == ["pg"]


def test_rules_cli_corrupt_target_overrides_exits_1(clean_env, monkeypatch, capsys):
    """A hand-corrupt override list is a refusal (1), never a traceback."""
    path = pinned_state(clean_env, monkeypatch)
    path.write_text(
        json.dumps({"target_overrides": [{"pattern": "Cruise*", "count": -1}]}),
        encoding="utf-8",
    )

    assert cli.main(["rules", "show"]) == 1
    captured = capsys.readouterr()
    assert str(path) in captured.err
    assert captured.out == ""


def test_rules_example_asset_matches_the_schema(tmp_path):
    """The shipped example loads, carries the schema's key order, round-trips."""
    example = (
        Path(__file__).resolve().parents[2]
        / "skills"
        / "edcopilot-canned-phrases"
        / "assets"
        / "rules-example.json"
    )
    keys = json.loads(
        example.read_text(encoding="utf-8"),
        object_pairs_hook=lambda pairs: [key for key, _ in pairs],
    )
    assert keys == SCHEMA_KEYS

    rules = load_rules(example)
    assert rules.target_total == 5
    assert rules.target_overrides, "the example should illustrate the shape"
    for override in rules.target_overrides:
        assert isinstance(override["pattern"], str) and override["pattern"].strip()
        assert isinstance(override["count"], int) and override["count"] >= 0

    # It round-trips: saving what loaded reproduces the same document.
    out = tmp_path / RULES_FILE_NAME
    save_rules(out, rules)
    assert load_rules(out) == rules


def test_rules_cli_corrupt_state_exits_1(clean_env, monkeypatch, capsys):
    """A corrupt rules file is a refusal (1), diagnosed on stderr, never a traceback."""
    path = pinned_state(clean_env, monkeypatch)
    path.write_text("{broken", encoding="utf-8")

    assert cli.main(["rules", "show"]) == 1
    captured = capsys.readouterr()
    assert str(path) in captured.err
    assert captured.out == ""


def test_rules_bare_command_is_usage_error(clean_env, capsys):
    """``rules`` without a subcommand is a usage error: exit 2, empty stdout."""
    assert cli.main(["rules"]) == 2
    captured = capsys.readouterr()
    assert captured.err.strip()
    assert captured.out == ""


def test_rules_cli_show_roundtrips(clean_env, monkeypatch, capsys):
    """CLI-written state reads back through both the CLI and the file.

    The state dir is pinned via the environment, so this exercises the whole
    chain: cmd_rules -> config.rules_file_path -> load_rules/save_rules.
    """
    path = pinned_state(clean_env, monkeypatch)

    assert cli.cmd_rules(["rules", "set", "target_total", "5"]) == 0
    assert cli.cmd_rules(["rules", "set", "include_original", "false"]) == 0
    assert cli.cmd_rules(["rules", "set", "themes", "war"]) == 0
    assert cli.cmd_rules(["rules", "show"]) == 0
    shown = json.loads(capsys.readouterr().out)
    assert shown["target_total"] == 5
    assert shown["include_original"] is False
    assert shown["themes"] == ["war"]

    # The file on disk matches what show reported, key order included.
    assert list(json.loads(path.read_text(encoding="utf-8"))) == SCHEMA_KEYS
