"""CLI entry point for the EDCoPilot system-content skill.

Every subcommand is a thin, scriptable wrapper around one function in the
``edcg`` package. Data subcommands print JSON on stdout; ``version`` prints its
value directly. Exit codes: 0 success, 1 check failure, 2 usage error; a usage
error's message goes to stderr, so stdout stays parseable. The scripts never
pause for a gate; they do refuse impossible or invalid operations.
"""

from __future__ import annotations

import argparse
import asyncio
import importlib
import json
import os
import platform
import subprocess
import sys
from dataclasses import asdict, is_dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

from edcg import __version__
from edcg.common import layout
from edcg.common.config import (
    CONFIG_FILENAME,
    ConfigError,
    ContentRootError,
    get_config,
    read_commander_name,
    resolve_content_root,
    resolve_edcopilot_root,
)
from edcg.common.layout import CUSTOM_FILE_NAME
from edcg.content.custom_file import (
    refresh_generated_readme,
    write_content,
    _append_co_author_trailer,
)
from edcg.content.markdb import custom_file_exists, markdb_add, markdb_remove
from edcg.content.push import push_system
from edcg.content.rewrite import get_system_content, rewrite_tag
from edcg.facts.facts import gather_facts
from edcg.facts.journal import find_journal_dir
from edcg.repo import branches
from edcg.repo.audit import build_audit_report
from edcg.repo.brief import build_update_scan, system_names, writing_brief_data
from edcg.repo.branches import RUNTIME_NOT_REPO_WARNING
from edcg.repo.dossier import save_definition
from edcg.repo.gitrepo import GitRepo
from edcg.repo.logs import check_logs, scope_failures
from edcg.repo.sequencing import ensure_definition, tag_systems
from edcg.repo.status import build_status, build_unreadable_status
from edcg.rules.validation import validate_content, validate_definition

_MAX_STATION_BODIES = 20

CONFIG_TEMPLATE = """\
# edcg content repository configuration.
#
# EDCoPilot's root — the directory the game installs into — is named by
# EDCG_EDCOPILOT_ROOT, then by the roots.edcopilot key below, then by asking
# the caller; the skill derives the "User custom files" folder as
# <root>\\User custom files and refuses when that child folder is missing.
[roots]
# edcopilot = "C:/EDCoPilot"

# The commander who prompts content generation. The Prompted-By line of the
# two-line attribution pair reads this name, or "unknown" while it is unset;
# doctor warns until it is configured.
[commander]
# name = "CMDR Your Name"
"""


class UsageError(Exception):
    """A command was called with a missing or malformed payload."""


# ---------------------------------------------------------------------------
# Output helpers
# ---------------------------------------------------------------------------


def _json_default(value: Any) -> Any:
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, set):
        return sorted(value)
    if isinstance(value, datetime):
        return value.isoformat()
    if is_dataclass(value):
        return asdict(value)
    return str(value)


def _emit_next_hint(message: str) -> None:
    """Print the workflow's next step to stderr, in doctor's prose form.

    The stderr prose precedent is markdb's ``warning:`` block and the
    ``UsageError`` handler in ``main``: advice and diagnosis never share a
    channel with the data answer. Doctor writes its ``fix:`` hints on stdout;
    these follow doctor's terse label-plus-sentence form, but on stderr, so a
    caller parsing stdout still sees a byte-identical payload while a caller
    reading the terminal is told which reference file carries the flow next.
    """
    print(f"next: {message}", file=sys.stderr)


def _emit(payload: Any) -> None:
    """Print JSON to stdout."""
    print(json.dumps(payload, indent=2, ensure_ascii=False, default=_json_default))


def _fail(message: str) -> int:
    _emit({"error": message})
    return 1


def _normalise_newlines(value: Any) -> Any:
    """Normalise CRLF to LF in every string a payload carries (D5).

    The writer applies its own newline policy; a payload that already carries
    CRLF would otherwise double the endings. Lists and dict values (such as
    rewrite-tag's ``replace`` map) are walked too, so every text *field* is
    normalised; dict keys are deliberately left as sent - rewriting a key
    could merge two keys that differ only in their line endings, and no
    writer interprets a key as text.
    """
    if isinstance(value, str):
        return value.replace("\r\n", "\n")
    if isinstance(value, list):
        return [_normalise_newlines(item) for item in value]
    if isinstance(value, dict):
        return {key: _normalise_newlines(item) for key, item in value.items()}
    return value


def _payload(*, normalise_newlines: bool = True) -> dict:
    """Read one JSON object from stdin.

    ``normalise_newlines=False`` preserves the payload's own CRLF endings so a
    validator can judge the input the caller actually sent (rules/validation.py
    pins that ``syntax.encoding`` judges the sent input, not a normalised copy).
    Writer commands keep the default and normalise.
    """
    text = sys.stdin.read()
    if not text.strip():
        raise UsageError(
            "error: expected a JSON payload on stdin\n"
            "fix: pipe a JSON object via stdin (e.g., cat payload.json | edcg ...); "
            "system_name still comes from stdin when using --*-file"
        )
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise UsageError(
            f"error: invalid JSON payload: {exc}\n"
            "fix: ensure your JSON is valid and well-formed"
        ) from exc
    if not isinstance(data, dict):
        raise UsageError(
            "error: JSON payload must be an object\n"
            "fix: the payload should be a JSON dictionary (object)"
        )
    if normalise_newlines:
        return _normalise_newlines(data)
    return data


def _require_fields(data: dict, spec: dict[str, type | tuple[type, bool]]) -> None:
    errors: list[str] = []
    for key, requirement in spec.items():
        if isinstance(requirement, tuple):
            expected_type, required = requirement
        else:
            expected_type, required = requirement, True

        if key not in data or data[key] is None:
            if required:
                errors.append(f"error: payload is missing required field {key!r}\nfix: include {key!r} — see this command's --help example")
        elif not isinstance(data[key], expected_type):
            actual_type = type(data[key]).__name__
            errors.append(f"error: payload field {key!r} must be a {expected_type.__name__}, got {actual_type}\nfix: pass {key!r} as a {expected_type.__name__}")
    if errors:
        raise UsageError("\n".join(errors))


# The payload each stdin command documents in its epilog and accepts at runtime.
# One table so the reader, the help example and the doc test cannot drift apart.
PAYLOAD_SPECS: dict[str, dict[str, type | tuple[type, bool]]] = {
    "validate-definition": {
        "dossier": str,
        "rules": str,
        "system_name": str,
        "all_rules": (str, False),
    },
    "save-definition": {
        "system_name": str,
        "dossier_md": str,
        "rules_toml": str,
        "commit_co_author": (str, False),
    },
    "validate-content": {"content": str, "system_name": str},
    "write-content": {
        "system_name": str,
        "content_block": (str, False),
        "model": (str, False),
        "thinking_level": (str, False),
        "commit_co_author": (str, False),
    },
    "rewrite-tag": {
        "system_name": str,
        "tag": str,
        "remove": (list, False),
        "replace": (dict, False),
        "add": (list, False),
    },
}

# The definition gate's override, documented identically on every gated command
# (B6). One string so no command's help can drift from its siblings'.
ALLOW_NO_DEFINITION_HELP = (
    "Pass when the human has chosen to skip the definition prerequisite"
)


def _resolve_input_path(raw: str) -> Path:
    """Resolve a ``--*-file`` value: absolute as given, else from the content root."""
    path = Path(raw)
    if path.is_absolute():
        return path
    return get_config().content_definitions_root / path


def _read_utf8(path: Path, field_name: str) -> str:
    """Read UTF-8 text for ``field_name``, or raise ``UsageError``.

    Decoded as ``utf-8-sig``: byte-identical to ``utf-8`` for a BOM-less file,
    and a leading BOM (a Windows editor's signature) is stripped instead of
    arriving as a stray ``U+FEFF`` that corrupts the first line of a dossier or
    rules file into misleading findings.

    A missing, unreadable or non-UTF-8 file is a usage fault: the caller meant
    to hand over text and did not, so the hint names the field, the path and
    the encoding that was expected.
    """
    try:
        raw = path.read_bytes()
    except OSError as exc:
        raise UsageError(
            f"error: could not read {field_name!r} from {path}: {exc.strerror or exc}\n"
            "fix: check that the file exists at that path and is readable"
        ) from exc
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise UsageError(
            f"error: {field_name!r} file is not valid UTF-8: {path} (byte {exc.start})\n"
            f"fix: re-save the file as UTF-8, or pass {field_name!r} as a JSON "
            "string on stdin"
        ) from exc


def _load_payload_files(
    data: dict, args: argparse.Namespace, flags: list[tuple[str, str]]
) -> None:
    """Fill payload fields from ``--<field>-file`` flags before validation.

    A field may arrive from stdin or from its file flag, never from both: no
    rule picks a winner, so the pair is a usage error. ``null`` does not count
    as supplied (the payload reader treats it as absent everywhere else), so a
    null field is simply overwritten by its file. Faults are collected so one
    call reports every bad file instead of only the first.
    """
    errors: list[str] = []
    for flag_attr, json_key in flags:
        raw = getattr(args, flag_attr)
        if raw is None:
            continue
        option = "--" + flag_attr.replace("_", "-")
        if data.get(json_key) is not None:
            errors.append(
                f"error: payload field {json_key!r} was given twice: in the JSON "
                f"payload and via {option}\n"
                f"fix: supply {json_key!r} either in the payload or as a file, "
                "not both"
            )
            continue
        try:
            # D5 at the file boundary: a CRLF file must not reach a writer with
            # its endings intact, or the writer's own newline policy doubles them
            # (\r\n becomes \r\r\n on disk). Same normalisation as _payload().
            data[json_key] = _normalise_newlines(
                _read_utf8(_resolve_input_path(raw), json_key)
            )
        except UsageError as exc:
            errors.append(str(exc))
    if errors:
        raise UsageError("\n".join(errors))


def _required(data: dict, key: str) -> Any:
    if key not in data or data[key] is None:
        raise UsageError(f"payload is missing required field {key!r}")
    return data[key]


def _validation_payload(result) -> dict:
    """``asdict`` the validation result into the CLI's JSON payload."""
    return asdict(result)


# ---------------------------------------------------------------------------
# doctor
# ---------------------------------------------------------------------------


def _python_version() -> tuple[int, int]:
    return (sys.version_info.major, sys.version_info.minor)


def _check_import(module: str) -> tuple[bool, str]:
    try:
        importlib.import_module(module)
    except Exception as exc:  # ImportError and anything the module raises
        return False, str(exc)
    return True, "importable"


def _git_config(key: str) -> Optional[str]:
    try:
        result = subprocess.run(
            ["git", "config", "--get", key],
            capture_output=True,
            text=True,
            timeout=30,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if result.returncode != 0:
        return None
    value = result.stdout.strip()
    return value or None


def _git_binary() -> Optional[str]:
    """The ``git --version`` line, or None when git is not on PATH.

    This is deliberately separate from the identity probe: without a binary the
    identity question is meaningless, and the ``git config`` hint would send the
    user to a command they cannot run.
    """
    try:
        result = subprocess.run(
            ["git", "--version"], capture_output=True, text=True, timeout=30
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if result.returncode != 0:
        return None
    return result.stdout.strip() or None


def _git_identity() -> tuple[Optional[str], Optional[str]]:
    return _git_config("user.name"), _git_config("user.email")


def _report_line(
    label: str, ok: bool, detail: str, hint: Optional[str] = None
) -> bool:
    print(f"{'OK  ' if ok else 'FAIL'} {label}: {detail}")
    if not ok and hint:
        print(f"     fix: {hint}")
    return ok


def command_doctor(args: argparse.Namespace) -> int:
    """One OK/FAIL line per check; exit 1 when anything fails."""
    passed = True

    major, minor = _python_version()
    passed &= _report_line(
        "python",
        (major, minor) >= (3, 12),
        f"Python {platform.python_version()} (3.14 or newer required)",
        "install Python 3.14 or newer and run the script with it",
    )

    for module, label, hint in (
        ("httpx", "httpx", "pip install httpx gitpython"),
        ("git", "gitpython", "pip install httpx gitpython"),
    ):
        ok, detail = _check_import(module)
        passed &= _report_line(label, ok, detail, hint)

    git_version = _git_binary()
    git_available = git_version is not None
    if git_available:
        passed &= _report_line("git", True, git_version)
    else:
        passed &= _report_line(
            "git",
            False,
            "git not found on PATH",
            "install git and put it on PATH",
        )

    if git_available:
        name, email = _git_identity()
        if name and email:
            passed &= _report_line(
                "git identity", True, f"{name} <{email}>"
            )
        else:
            missing = ", ".join(
                label for label, value in (("user.name", name), ("user.email", email))
                if not value
            )
            passed &= _report_line(
                "git identity",
                False,
                f"missing {missing}",
                'git config --global user.name "Your Name" && '
                'git config --global user.email "you@example.com"',
            )

    content_root: Optional[Path] = None
    try:
        content_root = resolve_content_root(Path.cwd(), os.environ)
    except ContentRootError as exc:
        passed &= _report_line(
            "content root",
            False,
            str(exc),
            "set EDCG_CONTENT_DEFINITIONS_ROOT to an existing writable directory",
        )
    else:
        state = layout.content_root_state(content_root)
        if state == "v1":
            passed &= _report_line(
                "content root",
                False,
                "v1 layout detected: migrate once before authoring - "
                "`git mv systems context/systems` and "
                "`git mv phrases context/npc-phrases`",
            )
        else:
            passed &= _report_line(
                "content root",
                True,
                f"{content_root} ({state})",
            )

    if content_root is None:
        passed &= _report_line(
            "EDCoPilot root", False, "content root unavailable",
            "fix the content root first",
        )
    else:
        resolved = resolve_edcopilot_root(content_root, os.environ)
        if resolved.path is not None:
            passed &= _report_line(
                "EDCoPilot root", True, f"{resolved.path} (source: {resolved.source})"
            )
        elif resolved.diagnosis is not None:
            passed &= _report_line(
                "EDCoPilot root",
                False,
                resolved.diagnosis,
                "set EDCG_EDCOPILOT_ROOT or update roots.edcopilot in the config "
                "file to EDCoPilot's root",
            )
        elif resolved.missing is not None:
            passed &= _report_line(
                "EDCoPilot root",
                False,
                f"expected folder does not exist: {resolved.missing}",
                "set EDCG_EDCOPILOT_ROOT or update roots.edcopilot in the config "
                "file to EDCoPilot's root",
            )
        elif resolved.stale is not None:
            passed &= _report_line(
                "EDCoPilot root",
                False,
                f"configured path no longer exists: {resolved.stale}",
                "update roots.edcopilot in the config file or set EDCG_EDCOPILOT_ROOT",
            )
        else:
            passed &= _report_line(
                "EDCoPilot root",
                False,
                "not configured (expected on first run)",
                "first run: set EDCG_EDCOPILOT_ROOT or store roots.edcopilot "
                "in the config file",
            )

    if content_root is not None:
        try:
            commander = read_commander_name(content_root)
        except ConfigError:
            # A config fault is reported where the config is read; doctor must
            # not turn it into a traceback on the way to its other checks.
            commander = None
        else:
            if commander is None:
                print(
                    "WARN commander: not configured - set [commander] name "
                    "in the config file"
                )

    # Check for journal directory
    journal_dir = find_journal_dir(os.environ)
    if journal_dir:
        passed &= _report_line(
            "journal", True, f"{journal_dir}"
        )
    else:
        # WARN instead of FAIL - journal visibility is informational, not a failure
        print("WARN journal: not found - set EDCG_JOURNAL_DIR or check Saved Games")
        # Don't update 'passed' to maintain doctor exit status

    return 0 if passed else 1


# ---------------------------------------------------------------------------
# init
# ---------------------------------------------------------------------------


def command_init(args: argparse.Namespace) -> int:
    root = resolve_content_root(Path.cwd(), os.environ)
    state = layout.content_root_state(root)
    if state == "v1":
        return _fail(
            f"{root} is already a content repository using the v1 layout: "
            "migrate it once first - `git mv systems context/systems` and "
            "`git mv phrases context/npc-phrases` - then run edcg.py init"
        )
    if state == "existing":
        return _fail(
            f"{root} is already a content repository: it has a "
            f"{layout.CONTEXT_DIR_NAME}/{layout.SYSTEMS_DIR_NAME} directory or "
            f"{CONFIG_FILENAME}"
        )

    created: list[str] = []

    config_file = root / CONFIG_FILENAME
    if not config_file.exists():
        config_file.write_text(CONFIG_TEMPLATE, encoding="utf-8", newline="\n")
        created.append(CONFIG_FILENAME)

    systems_directory = layout.systems_dir(root)
    if not systems_directory.is_dir():
        systems_directory.mkdir(parents=True)
        created.append(f"{layout.CONTEXT_DIR_NAME}/{layout.SYSTEMS_DIR_NAME}/")

    generated_directory = root / layout.GENERATED_DIR_NAME
    if not generated_directory.is_dir():
        generated_directory.mkdir(parents=True)
        created.append(f"{layout.GENERATED_DIR_NAME}/")

    # The generated/README.md template is written by the skill, never by hand.
    # It is created here (init is the creator); write_content refreshes it in
    # place afterwards. It is not listed in ``created`` — that list is pinned
    # by the init tests to the three scaffold entries.
    generated_readme = generated_directory / "README.md"
    refresh_generated_readme(generated_readme, create=True)

    git_info: dict[str, Any] = {"initialized": False, "commit": None}
    if not args.no_git:
        with GitRepo.init(root) as repo:
            # Stage only what init created. An existing repository may hold
            # unrelated untracked files; they must stay untracked.
            repo.add(CONFIG_FILENAME)
            repo.add(str(generated_readme.resolve().relative_to(repo.path)))
            commit_message = "edcg: scaffold content repository"
            commit_message = _append_co_author_trailer(commit_message, args.co_author)
            commit = repo.commit(commit_message)
        git_info = {"initialized": True, "commit": commit}
        if commit is None:
            return _fail(
                "git init succeeded but the scaffolding commit failed: "
                "configure user.name and user.email (run `edcg doctor`)"
            )

    _emit(
        {
            "content_root": str(root),
            "state": "blank",
            "created": created,
            "git": git_info,
        }
    )
    _emit_next_hint(
        "adopt the house rules (SKILL.md Setup step 3) - copy "
        "assets/all.rules.toml.example to context/systems/all.rules.toml and "
        "review each section with the user, then gather facts for the system"
    )
    _emit_next_hint(
        "offer a feature branch for review - edcg.py branch start "
        '"<description>"; run it only if the human accepts'
    )
    return 0


# ---------------------------------------------------------------------------
# facts, writing brief and update scan
# ---------------------------------------------------------------------------


def _facts_dict(facts) -> dict:
    """The gather-facts payload, with datetimes rendered as ISO 8601.

    This is a *projection*, not a generic renderer: it deliberately omits
    ``raven_sites``/``journal_data``/``inara_stations``/``spansh_stations`` and
    caps ``station_bodies`` at ``_MAX_STATION_BODIES``, which ``asdict`` cannot
    express.
    """
    return {
        "system_name": facts.system_name,
        "raven_system": {
            "architect": facts.raven_system.architect,
            "revision": facts.raven_system.revision,
            "bodies": facts.raven_system.bodies,
        }
        if facts.raven_system
        else None,
        "raven_sites_loaded": facts.raven_sites_loaded,
        "landable_stations": [
            {
                "name": station.name,
                "build_type": station.build_type,
                "facility_class": station.facility_class,
                "facility_name": station.facility_name,
                "body": station.body,
                "status": station.status,
                "source": station.source,
                "placement": station.placement,
            }
            for station in facts.landable_stations
        ],
        "non_landable_sites": [
            {
                "name": site.name,
                "build_type": site.build_type,
                "facility_class": site.facility_class,
                "facility_name": site.facility_name,
                "body": site.body,
                "status": site.status,
                "source": site.source,
                "placement": site.placement,
            }
            for site in facts.non_landable_sites
        ],
        "journal_only_stations": [
            {
                "name": station.name,
                "system": station.system,
                "timestamp": station.timestamp.isoformat(),
                "market_id": station.market_id,
            }
            for station in facts.journal_only_stations
        ],
        "station_bodies": [
            {
                "name": body.name,
                "sub_type": body.sub_type,
                "atmosphere": body.atmosphere,
                "temperature_k": body.temperature_k,
                "pressure_atm": body.pressure_atm,
                "gravity_g": body.gravity_g,
                "radius_km": body.radius_km,
                "volcanism": body.volcanism,
                "orbital_period_days": body.orbital_period_days,
                "landable": body.landable,
                "terraforming_state": body.terraforming_state,
            }
            for body in facts.station_bodies[:_MAX_STATION_BODIES]
        ],
        "station_bodies_omitted": max(
            0, len(facts.station_bodies) - _MAX_STATION_BODIES
        ),
        "conflicts": [
            {
                "field": conflict.field,
                "value": conflict.value,
                "sources": conflict.sources,
                "conflict": conflict.conflict,
                "details": conflict.details,
            }
            for conflict in facts.conflicts
        ],
    }


def command_gather_facts(args: argparse.Namespace) -> int:
    config = get_config()
    facts = asyncio.run(gather_facts(args.system, config))
    _emit(_facts_dict(facts))
    if facts.raven_system:
        _emit_next_hint(
            "interview with these Raven facts - read "
            "references/new-system-interview.md Phase 1 (high-level concept); "
            "do not re-ask what Raven answered"
        )
    else:
        _emit_next_hint(
            "no Raven entry - start the interview from the user's description; "
            "read references/new-system-interview.md Phase 1 (high-level concept)"
        )
    return 0


def command_writing_brief_data(args: argparse.Namespace) -> int:
    config = get_config()
    ensure_definition(
        config, args.system, allow_missing=args.allow_no_definition
    )
    _emit(writing_brief_data(config, args.system))
    return 0


def command_update_scan(args: argparse.Namespace) -> int:
    config = get_config()
    _emit(asyncio.run(build_update_scan(config, gather_facts)))
    return 0


def command_audit(args: argparse.Namespace) -> int:
    config = get_config()
    facts = asyncio.run(gather_facts(args.system, config))
    report = build_audit_report(facts, config)
    _emit(asdict(report))
    # A definition is the dossier AND rules pair: the shared predicate in layout
    # that the content commands' gate and status use. save-definition's is_new
    # still checks .exists() on the same pair (deferred follow-up), so the two
    # differ only where a directory sits at one of the paths. A half-written
    # pair (one file present) gets the new-system pointer, and save-definition
    # reports a scaffold for it too.
    if layout.has_definition(config, facts.system_name):
        _emit_next_hint(
            "this system has a definition - read references/update-interview.md "
            "and run the seven phases"
        )
    else:
        _emit_next_hint(
            "this system has no definition - read "
            "references/new-system-interview.md and run the six phases"
        )
    return 0 if report.passed else 1


# ---------------------------------------------------------------------------
# definitions and content
# ---------------------------------------------------------------------------


def command_validate_definition(args: argparse.Namespace) -> int:
    data = _payload()
    _load_payload_files(
        data,
        args,
        [
            ("dossier_file", "dossier"),
            ("rules_file", "rules"),
            ("all_rules_file", "all_rules"),
        ],
    )
    _require_fields(data, PAYLOAD_SPECS["validate-definition"])
    result = validate_definition(
        dossier=data["dossier"],
        rules=data["rules"],
        system_name=data["system_name"],
        all_rules=data.get("all_rules"),
    )
    _emit(_validation_payload(result))
    return 0 if result.passed else 1


def command_save_definition(args: argparse.Namespace) -> int:
    data = _payload()
    _load_payload_files(
        data,
        args,
        [("dossier_file", "dossier_md"), ("rules_file", "rules_toml")],
    )
    _require_fields(data, PAYLOAD_SPECS["save-definition"])
    result = save_definition(
        system_name=data["system_name"],
        dossier_md=data["dossier_md"],
        rules_toml=data["rules_toml"],
        commit_co_author=data.get("commit_co_author"),
    )
    _emit(
        {
            "commit_hash": result.commit_hash,
            "files_changed": result.files_changed,
        }
    )
    return 0


def command_validate_content(args: argparse.Namespace) -> int:
    # normalise_newlines=False: syntax.encoding must judge the payload's own
    # endings (rules/validation.py's pinned invariant), so the reader boundary
    # must not rewrite CRLF to LF here.
    data = _payload(normalise_newlines=False)
    _require_fields(data, PAYLOAD_SPECS["validate-content"])
    # After payload validation, before the rules run: a refused command must
    # not report a verdict on work the repository does not define yet.
    ensure_definition(
        get_config(),
        data["system_name"],
        allow_missing=args.allow_no_definition,
    )
    result = validate_content(
        content=data["content"],
        system_name=data["system_name"],
    )
    _emit(_validation_payload(result))
    return 0 if result.passed else 1


def command_write_content(args: argparse.Namespace) -> int:
    data = _payload()
    _require_fields(data, PAYLOAD_SPECS["write-content"])
    ensure_definition(
        get_config(),
        data["system_name"],
        allow_missing=args.allow_no_definition,
    )
    result = write_content(
        system_name=data["system_name"],
        content_block=data.get("content_block", ""),
        model=data.get("model"),
        thinking_level=data.get("thinking_level"),
        commit_co_author=data.get("commit_co_author"),
    )
    _emit(asdict(result))
    return 0


def command_push(args: argparse.Namespace) -> int:
    """Deploy one system's blocks: exit 0 success, 1 refusal, 2 usage (argparse)."""
    config = get_config()
    result = push_system(config, args.system, commit_co_author=args.co_author)
    _emit(asdict(result))
    return 0


def command_get_content(args: argparse.Namespace) -> int:
    _emit(get_system_content(args.system))
    return 0


def command_rewrite_tag(args: argparse.Namespace) -> int:
    data = _payload()
    _require_fields(data, PAYLOAD_SPECS["rewrite-tag"])
    ensure_definition(
        get_config(),
        data["system_name"],
        allow_missing=args.allow_no_definition,
    )
    result = rewrite_tag(
        system_name=data["system_name"],
        tag=data["tag"],
        remove=data.get("remove"),
        replace=data.get("replace"),
        add=data.get("add"),
    )
    _emit(result)
    return 0


def _warn_unmatched_tags(requested: list[str], modified: list[str]) -> None:
    """Make a marker no-op observable without turning it into a failure.

    A mistyped tag matches no authored content and the call stays a no-op, which
    is the old tool's parity behaviour. The warning names the tags so the caller
    can reconcile the station or tag name instead of assuming the marker landed.
    """
    matched = set(modified)
    seen: set[str] = set()
    missing: list[str] = []
    for tag in requested:
        stripped = tag.strip()
        if stripped and stripped not in seen and stripped not in matched:
            seen.add(stripped)
            missing.append(stripped)
    if not missing:
        return
    print(
        "warning: requested tag(s) matched no authored content: "
        + ", ".join(missing)
        + " — compare modified_tags to the tags you passed, then reconcile "
        "the station/tag name before proceeding",
        file=sys.stderr,
    )


def command_markdb(args: argparse.Namespace) -> int:
    data: dict = {}
    if not args.tag:
        data = _payload()
    tags = args.tag or _required(data, "tags")
    co_author = data.get("commit_co_author")

    if not custom_file_exists():
        config = get_config()
        resolved = resolve_edcopilot_root(config.content_definitions_root, os.environ)
        return _fail(
            f"custom file not found: {resolved.path / CUSTOM_FILE_NAME} "
            f"(EDCoPilot root: {resolved.path})"
        )

    # The definition gate follows the custom-file probe: a call with no file to
    # mark cannot run, and naming the file is the more immediate diagnosis.
    # markdb carries no system field, so every system its tags name must be
    # defined; a kind that declares no system part is exempt (D6).
    config = get_config()
    for system in tag_systems(tags):
        ensure_definition(
            config, system, allow_missing=args.allow_no_definition
        )

    if args.markdb_command == "add":
        result = markdb_add(tags, commit_co_author=co_author)
    else:
        result = markdb_remove(tags, commit_co_author=co_author)
    _warn_unmatched_tags(tags, result["modified_tags"])
    _emit(result)
    return 0


# ---------------------------------------------------------------------------
# status
# ---------------------------------------------------------------------------


def command_status(args: argparse.Namespace) -> int:
    """Print the workflow checklist; exit 0 for every repository state (D9).

    The report is prose on stdout, so a caller reads it as an answer rather than
    a payload. An unreadable configuration is reported as the repository's state
    instead of a failed check: the caller asked where things stand, and exit 1
    would read as a stop signal exactly where the human may want to push on.
    Usage errors keep argparse's exit 2.
    """
    try:
        config = get_config()
        block = build_status(config, args.system)
    except ConfigError as exc:
        block = build_unreadable_status(str(exc))
    print(block)
    return 0


# ---------------------------------------------------------------------------
# check-logs
# ---------------------------------------------------------------------------


def _parse_since(raw: str) -> datetime:
    try:
        moment = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError as exc:
        raise UsageError(
            f"--since must be an ISO 8601 timestamp: {raw!r}"
        ) from exc
    if moment.tzinfo is None:
        moment = moment.astimezone()
    return moment


def _custom_file_mtime(root: Path) -> Optional[datetime]:
    custom_file = root / CUSTOM_FILE_NAME
    if not custom_file.is_file():
        return None
    return datetime.fromtimestamp(custom_file.stat().st_mtime).astimezone()


def command_check_logs(args: argparse.Namespace) -> int:
    config = get_config()
    resolved = resolve_edcopilot_root(config.content_definitions_root, os.environ)
    if resolved.path is None:
        _emit(
            {
                "checked": False,
                "log_path": None,
                "since": None,
                "failures": [],
                "skipped_update": False,
                "ok": False,
                "summary": (
                    "Could not resolve EDCoPilot's root"
                    + (f": configured path no longer exists: {resolved.stale}"
                       if resolved.stale is not None else "")
                ),
            }
        )
        return 1

    since = _parse_since(args.since) if args.since else _custom_file_mtime(
        resolved.path
    )
    report = check_logs(
        resolved.path, since, configured=config.edcopilot_logs_dir
    )

    if args.system:
        report["system"] = args.system
        if report["checked"]:
            systems = system_names(config)
            failures = scope_failures(report["failures"], args.system, systems)
            report["failures"] = failures
            report["ok"] = not failures and not report["skipped_update"]
            if failures:
                report["summary"] = (
                    f"{len(failures)} UPDATEDB failure(s) in the new log."
                )
            elif report["skipped_update"]:
                report["summary"] = (
                    "EDCoPilot did not process a change: the custom file was "
                    "unchanged since the last update."
                )
            else:
                report["summary"] = (
                    "No UPDATEDB failures in the log written after the restart."
                )

    _emit(report)
    if report["checked"] and not report["ok"]:
        return 1
    return 0


# ---------------------------------------------------------------------------
# branch orchestration
# ---------------------------------------------------------------------------


def command_branch_start(args: argparse.Namespace) -> int:
    result = branches.start_branch(args.description)
    _emit(asdict(result))
    if RUNTIME_NOT_REPO_WARNING in result.warnings:
        print(f"warning: {RUNTIME_NOT_REPO_WARNING}", file=sys.stderr)
    return 0


def command_branch_status(args: argparse.Namespace) -> int:
    _emit(asdict(branches.branch_status()))
    return 0


def command_branch_review(args: argparse.Namespace) -> int:
    print(branches.review_branch())
    return 0


def command_branch_finalize(args: argparse.Namespace) -> int:
    result = branches.finalize_branch(merge=args.merge, push=args.push)
    _emit(asdict(result))

    # Exit policy keys off what the push actually did, never off `merged`: a
    # successful push is success even when no merge happened, and a partial or
    # refused push is not success even when the merge did happen.
    if result.push_status in {"failed", "nothing_to_push", "partial"}:
        return 1
    return 0


def command_branch_abort(args: argparse.Namespace) -> int:
    _emit(asdict(branches.abort_branch(confirm=args.confirm)))
    return 0


def command_version(args: argparse.Namespace) -> int:
    print(__version__)
    return 0


# ---------------------------------------------------------------------------
# Parser and dispatch
# ---------------------------------------------------------------------------


class _FinalizeFlag(argparse.Action):
    """Store a ``branch finalize`` flag, rejecting ``--no-merge`` with ``--push``.

    The pair has no meaning: a push carries the default branch, which the merge
    produces, so there is nothing to push before a merge. Accepting the pair
    would silently drop the request, so it fails as a usage error instead.
    """

    def __init__(self, option_strings, dest, const, **kwargs):
        super().__init__(option_strings, dest, nargs=0, const=const, **kwargs)

    def __call__(self, parser, namespace, values, option_string=None):
        setattr(namespace, self.dest, self.const)
        merge = namespace.merge
        push = namespace.push
        if push and not merge:
            parser.error(
                "--no-merge cannot be combined with --push: without a merge "
                "there is nothing to push"
            )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="edcg",
        description="EDCoPilot system-content authoring commands",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""Exit codes: 0 success, 1 check failure, 2 usage error.

Major command groups:
resume: status
setup: doctor/init
authoring: gather-facts/validate-definition/save-definition/writing-brief-data/validate-content/write-content/get-content/update-scan/rewrite-tag
deploy: push
markers: markdb/check-logs
review: audit/branch
""",
    )
    subparsers = parser.add_subparsers(
        dest="command",
        metavar="<command>",
        help="Available commands; each one's --help documents its flags and examples",
    )

    doctor_parser = subparsers.add_parser(
        "doctor", help="Check Python, packages, git and roots"
    )
    doctor_parser.set_defaults(func=command_doctor)

    init_parser = subparsers.add_parser(
        "init", help="Scaffold a blank content repository"
    )
    init_parser.add_argument(
        "--no-git", action="store_true", help="Do not run git init"
    )
    init_parser.add_argument(
        "--co-author",
        help="Co-author trailer value for the scaffolding commit (formatted as '🤖 <harness> (<models>) <email>')",
        default=None,
    )
    init_parser.set_defaults(func=command_init)

    gather_parser = subparsers.add_parser(
        "gather-facts", help="Gather a system's facts as JSON"
    )
    gather_parser.add_argument("--system", required=True, help="System name")
    gather_parser.set_defaults(func=command_gather_facts)

    definition_parser = subparsers.add_parser(
        "validate-definition",
        help=(
            "Validate a dossier and rules pair (JSON on stdin, or "
            "--dossier-file/--rules-file[/--all-rules-file] file flags)"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""Example, every field as JSON on stdin:
  python edcg.py validate-definition < definition.json

Where definition.json is:
{
  "system_name": "Test System",
  "dossier": "# Test System - system dossier\\n...",
  "rules": "[system]\\nnames = [\\"Test System\\"]\\n",
  "all_rules": "[rules.content.station_landable]\\nseverity = \\"error\\"\\n"
}

Or keep the three large fields in files and pass only the rest on stdin:
  python edcg.py validate-definition --dossier-file dossier.md --rules-file rules.toml --all-rules-file all_rules.toml < system_name.json

system_name.json is {"system_name": "Test System"}. Relative paths resolve
from the content root; absolute paths are accepted as given. A field must come
from the payload or from its file flag, never both.""",
    )
    definition_parser.add_argument(
        "--dossier-file",
        metavar="PATH",
        help="Read the dossier text from PATH instead of the 'dossier' field",
    )
    definition_parser.add_argument(
        "--rules-file",
        metavar="PATH",
        help="Read the rules TOML from PATH instead of the 'rules' field",
    )
    definition_parser.add_argument(
        "--all-rules-file",
        metavar="PATH",
        help="Read the all-rules TOML from PATH instead of the 'all_rules' field",
    )
    definition_parser.set_defaults(func=command_validate_definition)
    save_parser = subparsers.add_parser(
        "save-definition",
        help=(
            "Save a dossier and rules pair (JSON on stdin, or "
            "--dossier-file/--rules-file file flags)"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""Example, every field as JSON on stdin:
  python edcg.py save-definition < definition.json

Where definition.json is:
{
  "system_name": "Test System",
  "dossier_md": "# Test System - system dossier\\n...",
  "rules_toml": "[system]\\nnames = [\\"Test System\\"]\\n",
  "commit_co_author": "<harness> (<models>) <email>"
}

Or keep the two large fields in files and pass only the rest on stdin:
  python edcg.py save-definition --dossier-file dossier.md --rules-file rules.toml < system_name.json

system_name.json is {"system_name": "Test System"}. Relative paths resolve
from the content root; absolute paths are accepted as given. A field must come
from the payload or from its file flag, never both.""",
    )
    save_parser.add_argument(
        "--dossier-file",
        metavar="PATH",
        help="Read the dossier markdown from PATH instead of the 'dossier_md' field",
    )
    save_parser.add_argument(
        "--rules-file",
        metavar="PATH",
        help="Read the rules TOML from PATH instead of the 'rules_toml' field",
    )
    save_parser.set_defaults(func=command_save_definition)

    brief_parser = subparsers.add_parser(
        "writing-brief-data",
        help="Computed writing-brief data as JSON",
        description=(
            "The brief is computed from the dossier and rules pair, so "
            "--allow-no-definition cannot substitute for a definition: the "
            "flag only lifts the gate and records the human's skip."
        ),
    )
    brief_parser.add_argument("--system", required=True, help="System name")
    brief_parser.add_argument(
        "--allow-no-definition",
        action="store_true",
        help=ALLOW_NO_DEFINITION_HELP,
    )
    brief_parser.set_defaults(func=command_writing_brief_data)

    content_validate_parser = subparsers.add_parser(
        "validate-content", help="Validate a content block (JSON on stdin)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""Example:
  python edcg.py validate-content < content.json

Where content.json is:
{
  "system_name": "Test System",
  "content": "Hello world."
}""",
    )
    content_validate_parser.add_argument(
        "--allow-no-definition",
        action="store_true",
        help=ALLOW_NO_DEFINITION_HELP,
    )
    content_validate_parser.set_defaults(func=command_validate_content)
    write_parser = subparsers.add_parser(
        "write-content", help="Append a content block (JSON on stdin)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""Example:
  python edcg.py write-content < content.json

Where content.json is:
{
  "content_block": "@SystemGreeting<~>Test System\\nHello world.\\n",
  "system_name": "Test System",
  "model": "<model id>",
  "thinking_level": "<thinking level>",
  "commit_co_author": "<harness> (<models>) <email>"
}

Each block is written with the two-line attribution pair (Prompted-By from the
content repository's commander name, Authored-By from model + thinking_level).""",
    )
    write_parser.add_argument(
        "--allow-no-definition",
        action="store_true",
        help=ALLOW_NO_DEFINITION_HELP,
    )
    write_parser.set_defaults(func=command_write_content)

    content_parser = subparsers.add_parser(
        "get-content", help="Authored content for a system as JSON"
    )
    content_parser.add_argument("--system", required=True, help="System name")
    content_parser.set_defaults(func=command_get_content)

    scan_parser = subparsers.add_parser(
        "update-scan", help="Scan every system for fact changes as JSON"
    )
    scan_parser.set_defaults(func=command_update_scan)
    rewrite_parser = subparsers.add_parser(
        "rewrite-tag", help="Rewrite one tag's dialog (JSON on stdin)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""Example:
  python edcg.py rewrite-tag < payload.json

Where payload.json is:
{
  "system_name": "Test System",
  "tag": "@SystemGreeting<~>Test System",
  "replace": {
    "Hello world.": "Hi there!"
  }
}""",
    )
    rewrite_parser.add_argument(
        "--allow-no-definition",
        action="store_true",
        help=ALLOW_NO_DEFINITION_HELP,
    )
    rewrite_parser.set_defaults(func=command_rewrite_tag)

    push_parser = subparsers.add_parser(
        "push", help="Deploy one system's blocks from the generated family file into the live custom file",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""Example:
  python edcg.py push --system "Test System"

Deploys only that system's authored blocks: the generated family file's blocks
whose tag line contains --system's name (case-insensitive; the two-line pair
carries no system= field), or whose legacy provenance marker carries
system=<slug>. Every other line in the live custom file is preserved verbatim.
The previous live file is backed up to <live folder>/backups/ before writing;
close EDCoPilot first.

Exit codes: 0 success, 1 refusal (error:/fix: lines), 2 usage error.""",
    )
    push_parser.add_argument("--system", required=True, help="System name")
    push_parser.add_argument(
        "--co-author",
        help="Co-author trailer value for the runtime-repo commit (formatted as '🤖 <harness> (<models>) <email>')",
        default=None,
    )
    push_parser.set_defaults(func=command_push)

    markdb_parser = subparsers.add_parser(
        "markdb", help="Add or remove UPDATEDB markers"
    )
    markdb_subparsers = markdb_parser.add_subparsers(
        dest="markdb_command", metavar="add|remove", help="Marker action"
    )
    markdb_subparsers.required = True
    markdb_examples = {
        "add": """Example:
  python edcg.py markdb add --tag "@SystemGreeting<~>Test System" --tag "@SystemBroadcast<~>Test System"

Or pass the tags as JSON on stdin:
{
  "tags": ["@SystemGreeting<~>Test System"],
  "commit_co_author": "<harness> (<models>) <email>"
}""",
        "remove": """Example:
  python edcg.py markdb remove --tag "@SystemGreeting<~>Test System" --tag "@SystemBroadcast<~>Test System"

Or pass the tags as JSON on stdin:
{
  "tags": ["@SystemGreeting<~>Test System"],
  "commit_co_author": "<harness> (<models>) <email>"
}""",
    }
    for action in ("add", "remove"):
        action_parser = markdb_subparsers.add_parser(
            action,
            help=f"{action.capitalize()} UPDATEDB markers for the given tags",
            formatter_class=argparse.RawDescriptionHelpFormatter,
            epilog=markdb_examples[action],
        )
        action_parser.add_argument(
            "--tag",
            action="append",
            default=[],
            help="Exact tag line (repeatable; otherwise JSON on stdin)",
        )
        action_parser.add_argument(
            "--allow-no-definition",
            action="store_true",
            help=ALLOW_NO_DEFINITION_HELP,
        )
        action_parser.set_defaults(func=command_markdb)

    logs_parser = subparsers.add_parser(
        "check-logs", help="Check EDCoPilot's log after a restart",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""Example:
  python edcg.py check-logs --system "Test System" --since "2026-01-01T00:00:00Z"

If --since is not provided, it defaults to the mtime of the custom file.
""",
    )
    logs_parser.add_argument(
        "--since", help="ISO 8601 timestamp (default: custom-file mtime)"
    )
    logs_parser.add_argument("--system", help="Scope failures to this system")
    logs_parser.set_defaults(func=command_check_logs)

    audit_parser = subparsers.add_parser(
        "audit", help="Audit a system across the four sources"
    )
    audit_parser.add_argument("--system", required=True, help="System name")
    audit_parser.set_defaults(func=command_audit)

    status_parser = subparsers.add_parser(
        "status",
        help="Print the workflow checklist derived from the repository",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""Example:
  python edcg.py status
  python edcg.py status --system "Test System"

Without --system, status prints the repository-wide lines and one state line per
system. With --system, it prints that system's full checklist.

Every line is derived from the repository and files - the config file,
context/systems/, the custom file and its UPDATEDB markers, and git history - so conversation-only
steps (the interview) are worded as invisible rather than inferred. status exits
0 for every state: a report is not a failed check.
""",
    )
    status_parser.add_argument(
        "--system", help="Print the full checklist for this system"
    )
    status_parser.set_defaults(func=command_status)

    branch_parser = subparsers.add_parser(
        "branch", help="Two-repository branch orchestration"
    )
    branch_subparsers = branch_parser.add_subparsers(
        dest="branch_command",
        metavar="start|status|review|finalize|abort",
        help="Branch action",
    )
    branch_subparsers.required = True
    start_parser = branch_subparsers.add_parser(
        "start", help="Start a feature branch in both repositories"
    )
    start_parser.add_argument("description", nargs="?", help="Branch description")
    start_parser.set_defaults(func=command_branch_start)
    branch_status_parser = branch_subparsers.add_parser(
        "status", help="Show branch status"
    )
    branch_status_parser.set_defaults(func=command_branch_status)
    review_parser = branch_subparsers.add_parser("review", help="Review branch changes")
    review_parser.set_defaults(func=command_branch_review)
    finalize_parser = branch_subparsers.add_parser(
        "finalize", help="Merge the feature branch into the default branch",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""Example:
  python edcg.py branch finalize --merge --push

--merge is the default; --no-merge leaves the work on the feature branch.
--no-merge cannot be combined with --push: nothing exists to push before a merge.
""",
    )
    finalize_parser.add_argument(
        "--merge", dest="merge", action=_FinalizeFlag, const=True,
        help="Merge (default)",
    )
    finalize_parser.add_argument(
        "--no-merge", dest="merge", action=_FinalizeFlag, const=False,
        help="Do not merge",
    )
    finalize_parser.add_argument(
        "--push", action=_FinalizeFlag, const=True,
        help="Push the default branch",
    )
    finalize_parser.set_defaults(merge=True, push=False, func=command_branch_finalize)
    abort_parser = branch_subparsers.add_parser(
        "abort", help="Discard the feature branch",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""Example:
  python edcg.py branch abort --confirm

Without --confirm it only reports what would be discarded.
""",
    )
    abort_parser.add_argument(
        "--confirm", action="store_true", help="Actually delete the branch"
    )
    abort_parser.set_defaults(func=command_branch_abort)

    version_parser = subparsers.add_parser("version", help="Print the version string")
    version_parser.set_defaults(func=command_version)

    return parser


def main(argv: Optional[list[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command is None:
        parser.print_help()
        return 0

    try:
        return args.func(args)
    except UsageError as exc:
        # A usage error is not a data answer: the message goes to stderr so a
        # caller parsing stdout never mistakes it for a payload.
        print(str(exc), file=sys.stderr)
        return 2
    except (FileNotFoundError, ValueError, ConfigError, OSError) as exc:
        return _fail(str(exc))


if __name__ == "__main__":
    raise SystemExit(main())
