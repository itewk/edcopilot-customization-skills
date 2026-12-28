"""CLI entry point for the EDCoPilot space-chatter skill.

Every subcommand is a thin, scriptable wrapper around one function in the
``edcsc`` package. Exit codes: 0 success, 1 refused/findings, 2 usage error;
a usage error's message goes to stderr, so stdout stays parseable. argparse
owns the parse-error exit (2, message on stderr); ``doctor`` checks the
environment, roots and state files with ``OK``/``FAIL``/``WARN`` lines,
``status`` prints a prose state summary and always exits 0, the ``version``
subcommand prints the release version, ``rules`` shows and edits the
persistent rules state file, ``validate`` checks the generated family file
(or the live custom file with ``--live``), printing aggregated
``error:``/``warning:`` findings to stderr (exit 1 when any error-level
finding exists), ``write`` validates a payload against the rules and writes
the generated family file, its manifest and the shared
``generated/README.md``, ``content`` prints the generated content as JSON for
maintenance, and ``push`` validates the generated family file and deploys it
to the live custom file: when the live file's folder is itself a git
repository (the runtime deployed-output repository), the changed live file is
committed there through the stdlib ``subprocess`` git helpers in
:mod:`edcsc.write.runtime_git` (subject ``feat: deploy space chatter custom
file`` with a ``Co-authored-by:`` trailer from ``--co-author``; no timestamped
backup; a dirty tree or missing co-author refuses before writing;
``EDCSC_AUTO_COMMIT=false`` writes without committing); otherwise non-empty
previous live content is backed up under ``<state_dir>/backups/``. An
unchanged live file is a no-op. ``doctor`` reports a ``runtime repo`` line
(``OK`` for a git-backed custom files folder with auto-commit on/off, ``WARN``
for a non-git folder that uses timestamped backups).
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import re
import sys
from pathlib import Path

from edcsc import __version__
from edcsc.common import config
from edcsc.common.attribution import (
    ATTRIBUTION_SKILL,
    render_attribution,
)
from edcsc.state.events_rules import (
    EVENTS_LIST_KEYS,
    EVENTS_SCALAR_KEYS,
    EventsRulesError,
    TargetOverride,
    effective_target,
    events_rules_problems,
    format_events_rules_json,
    load_events_rules,
    matched_override,
    resolve_events_targets,
    resolve_events_theme_balance,
    save_events_rules,
)
from edcsc.state.events_tags import OWNED_TAGS
from edcsc.state.manifest import ManifestError, load_manifest
from edcsc.state.rules import (
    LIST_KEYS,
    RulesError,
    Theme,
    format_number,
    load_rules,
    resolve_targets,
    rules_problems,
    save_rules,
)
from edcsc.validate.checks import (
    Finding,
    master_token_inventory,
    parse_space_chatter,
    validate_content,
)
from edcsc.validate.events_checks import (
    master_event_observations,
    parse_events_file,
    validate_events_content,
)
from edcsc.write.events_writer import (
    EventsContentError,
    EventsPayloadError,
    _family_renderings,
    push_events_family,
    read_events_content,
    write_events_content,
)
from edcsc.write.runtime_git import is_git_repo
from edcsc.write.writer import (
    ContentError,
    PayloadError,
    PushError,
    push_family,
    read_content,
    refresh_generated_readme,
    write_content,
)


def command_version(args: argparse.Namespace) -> int:
    """Print the release version and nothing else."""
    print(__version__)
    return 0


# ---------------------------------------------------------------------------
# doctor
# ---------------------------------------------------------------------------


def _report_line(
    label: str, ok: bool, detail: str, hint: str | None = None
) -> bool:
    """Print one ``OK``/``FAIL`` doctor line, with a ``fix:`` hint under FAIL."""
    print(f"{'OK  ' if ok else 'FAIL'} {label}: {detail}")
    if not ok and hint:
        print(f"     fix: {hint}")
    return ok


def _warn_line(label: str, detail: str) -> None:
    """Print a bare ``WARN`` doctor line (never moves the exit code)."""
    print(f"WARN {label}: {detail}")


def _doctor(args: argparse.Namespace) -> int:
    """Environment and path checks: exit 1 on any FAIL, 0 otherwise.

    ``OK``/``FAIL`` lines carry the path detail; failures add an indented
    ``fix:`` hint. Optional state files (master, rules, generated, manifest)
    that simply do not exist yet are bare ``WARN`` lines and never move the
    exit code; corrupt rules or manifest state is a FAIL. After the custom
    files folder check (when the folder exists) a ``runtime repo`` line
    reports whether that folder is a git repository (``OK`` with auto-commit
    on/off) or not (``WARN``: push keeps timestamped backups under
    ``<state_dir>/backups``); the WARN never moves the exit code.
    """
    passed = True
    env = dict(os.environ)

    major, minor = sys.version_info.major, sys.version_info.minor
    passed &= _report_line(
        "python",
        (major, minor) >= (3, 14),
        f"Python {platform.python_version()} (3.14 or newer required)",
        "install Python 3.14 or newer and run the script with it",
    )

    content_root = config.content_root(env)
    content_detail = (
        f"{content_root} (source: {config.content_root_source(env)})"
    )
    try:
        config.probe_writable(content_root)
    except config.ContentRootError:
        passed &= _report_line(
            "content root",
            False,
            content_detail,
            "set EDCSC_CONTENT_ROOT (or EDCG_CONTENT_DEFINITIONS_ROOT) to an "
            "existing writable content repo directory, or run from the "
            "content repo",
        )
    else:
        passed &= _report_line("content root", True, content_detail)

    root = config.edcopilot_root(env)
    root_detail = f"{root} (source: {config.edcopilot_root_source(env)})"
    if root.is_dir():
        passed &= _report_line("edcopilot root", True, root_detail)
    else:
        passed &= _report_line(
            "edcopilot root",
            False,
            root_detail,
            "set EDCSC_EDCOPILOT_ROOT (or EDCG_EDCOPILOT_ROOT) to EDCoPilot's "
            "root, or set [roots].edcopilot in the content config "
            "edcopilot-customization-generator.toml",
        )

    custom_dir = config.custom_files_dir(env)
    if custom_dir.is_dir():
        passed &= _report_line("custom files folder", True, str(custom_dir))
        if is_git_repo(custom_dir):
            auto_commit_label = "on" if config.auto_commit(env) else "off"
            passed &= _report_line(
                "runtime repo",
                True,
                f"{custom_dir} (git repository; auto-commit "
                f"{auto_commit_label})",
            )
        else:
            _warn_line(
                "runtime repo",
                f"{custom_dir} is not a git repository - push keeps "
                f"timestamped backups under "
                f"{config.state_dir(env) / 'backups'}",
            )
    else:
        passed &= _report_line(
            "custom files folder",
            False,
            str(custom_dir),
            "create the 'User custom files' folder under EDCoPilot's root or "
            "check that EDCSC_EDCOPILOT_ROOT points at EDCoPilot",
        )

    master = config.master_file_path(env)
    if master.is_file():
        passed &= _report_line("master file", True, str(master))
    else:
        _warn_line(
            "master file",
            f"not found - {master} (token validation limited to wiki tokens)",
        )

    rules_path = config.rules_file_path(env)
    if not rules_path.is_file():
        _warn_line("rules file", f"not found - {rules_path}")
    else:
        try:
            load_rules(rules_path)
        except RulesError as exc:
            passed &= _report_line(
                "rules file",
                False,
                str(exc),
                "repair or remove the corrupt rules file, then configure the "
                "rules again with the edcsc rules commands",
            )
        else:
            passed &= _report_line("rules file", True, str(rules_path))

    family = config.family_file_path(env)
    if family.is_file():
        passed &= _report_line("generated file", True, str(family))
    else:
        _warn_line("generated file", f"not found - {family}")

    manifest_path = config.manifest_file_path(env)
    try:
        manifest = load_manifest(manifest_path)
    except ManifestError as exc:
        passed &= _report_line(
            "manifest",
            False,
            str(exc),
            "repair or regenerate the manifest with edcsc write, then run "
            "doctor again",
        )
    else:
        if manifest is None:
            _warn_line("manifest", f"not found - {manifest_path}")
        else:
            passed &= _report_line("manifest", True, str(manifest_path))

    events_rules_path = config.events_rules_file_path(env)
    if not events_rules_path.is_file():
        _warn_line("events rules", f"not found - {events_rules_path}")
    else:
        try:
            load_events_rules(events_rules_path)
        except EventsRulesError as exc:
            passed &= _report_line(
                "events rules",
                False,
                str(exc),
                "repair or remove the corrupt events rules file, then "
                "configure the rules again with the edcsc events rules "
                "commands",
            )
        else:
            passed &= _report_line(
                "events rules", True, str(events_rules_path)
            )

    events_family = config.events_family_file_path(env)
    if events_family.is_file():
        passed &= _report_line("events generated", True, str(events_family))
    else:
        _warn_line("events generated", f"not found - {events_family}")

    speech_master = config.speech_extensions_master_file_path(env)
    if speech_master.is_file():
        passed &= _report_line(
            "speech extensions master", True, str(speech_master)
        )
    else:
        _warn_line(
            "speech extensions master",
            f"not found - {speech_master} (token validation limited to the "
            "shipped baseline)",
        )

    speech_live = config.speech_extensions_custom_file_path(env)
    if speech_live.is_file():
        passed &= _report_line(
            "speech extensions live", True, str(speech_live)
        )
    else:
        _warn_line(
            "speech extensions live", f"not found - {speech_live}"
        )

    return 0 if passed else 1


# ---------------------------------------------------------------------------
# rules
# ---------------------------------------------------------------------------

# Scalar keys ``rules set`` accepts a single value for.
_SCALAR_KEYS = (
    "total_conversations",
    "min_turns",
    "max_turns",
    "canon_as_reality",
    "language",
)

# A bare integer literal (optional leading minus; range checks decide whether
# a negative value is a refusal rather than a usage error).
_INT_RE = re.compile(r"-?\d+\Z")


def _rules_usage(message: str) -> int:
    """Report a rules usage error: message on stderr, exit 2, empty stdout."""
    print(f"edcsc rules: {message}", file=sys.stderr)
    return 2


def _diagnose(error: str, fix: str) -> int:
    """Report an error/fix refusal pair on stderr and return exit 1."""
    print(f"error: {error}", file=sys.stderr)
    print(f"fix: {fix}", file=sys.stderr)
    return 1


def _save_rules_or_refuse(rules, path) -> int:
    """``save_rules`` with an unwritable-state-dir diagnosis: exit 1, no traceback."""
    try:
        save_rules(path, rules)
    except OSError as exc:
        return _diagnose(
            f"cannot save the rules file {path}: {exc}",
            "check that the content root and its context/space-chatter folder "
            "exist and are writable, then run the command again",
        )
    return 0


def _parse_bool(text: str) -> bool | None:
    """``true``/``false`` case-insensitively only; anything else is None."""
    lowered = text.strip().lower()
    if lowered == "true":
        return True
    if lowered == "false":
        return False
    return None


def _parse_int(text: str) -> int | None:
    """A bare integer literal, or None when ``text`` is not one."""
    if not _INT_RE.match(text):
        return None
    return int(text)


def _normalize_percent(value: float) -> int | float:
    """Store integral percentages as ints so JSON shows ``60``, not ``60.0``."""
    if float(value).is_integer():
        return int(value)
    return float(value)


def _format_percent(value: int | float) -> str:
    """Display a percent value compactly (``60`` for 60.0)."""
    return format_number(value)


def _set_scalar(rules, path, key: str, raw: str) -> int:
    """Apply one ``rules set <key> <value>`` edit, validating the value.

    Type failures are usage errors (exit 2); range refusals are diagnosed
    refusals (exit 1) and leave the state file untouched. On success the new
    value is printed as ``edcsc: <key> = <json value>``.
    """
    if key == "canon_as_reality":
        parsed_bool = _parse_bool(raw)
        if parsed_bool is None:
            return _rules_usage(f"{key} expects true or false, got {raw!r}")
        rules.canon_as_reality = parsed_bool
    elif key in ("total_conversations", "min_turns", "max_turns"):
        parsed_int = _parse_int(raw)
        if parsed_int is None:
            return _rules_usage(f"{key} expects an integer, got {raw!r}")
        if key == "total_conversations":
            if parsed_int <= 0:
                return _diagnose(
                    f"total_conversations must be a positive integer, got "
                    f"{parsed_int}",
                    "pass a positive integer (e.g. "
                    "edcsc rules set total_conversations 20)",
                )
            rules.total_conversations = parsed_int
        elif key == "min_turns":
            if parsed_int < 1:
                return _diagnose(
                    f"min_turns must be at least 1, got {parsed_int}",
                    "pass an integer of 1 or greater (e.g. "
                    "edcsc rules set min_turns 2)",
                )
            if parsed_int > rules.max_turns:
                return _diagnose(
                    f"min_turns ({parsed_int}) must not exceed max_turns "
                    f"({rules.max_turns})",
                    "raise max_turns first or choose a min_turns no greater "
                    "than max_turns",
                )
            rules.min_turns = parsed_int
        else:  # max_turns
            if parsed_int < 1:
                return _diagnose(
                    f"max_turns must be at least 1, got {parsed_int}",
                    "pass an integer of 1 or greater (e.g. "
                    "edcsc rules set max_turns 6)",
                )
            if parsed_int < rules.min_turns:
                return _diagnose(
                    f"max_turns ({parsed_int}) must not be less than "
                    f"min_turns ({rules.min_turns})",
                    "lower min_turns first or choose a max_turns no less "
                    "than min_turns",
                )
            rules.max_turns = parsed_int
    else:  # language
        cleaned = raw.strip()
        if not cleaned:
            return _diagnose(
                "language must be a non-empty string",
                'pass a language name (e.g. edcsc rules set language "English")',
            )
        rules.language = cleaned

    status = _save_rules_or_refuse(rules, path)
    if status != 0:
        return status
    shown = json.dumps(getattr(rules, key), ensure_ascii=False)
    print(f"edcsc: {key} = {shown}")
    return 0


def _list_set(rules, path, key: str, items: list[str]) -> int:
    """Replace a list key with ``items``; no items clears the list.

    Blank (empty or whitespace-only) items are refused (exit 1). Items are
    stored stripped of surrounding whitespace.
    """
    cleaned: list[str] = []
    for item in items:
        if not item.strip():
            return _diagnose(
                f"{key} items must be non-empty strings, got {item!r}",
                f"pass one or more non-empty items (e.g. "
                f"edcsc rules list-set {key} dry clipped) or none to clear "
                "the list",
            )
        cleaned.append(item.strip())
    setattr(rules, key, cleaned)

    status = _save_rules_or_refuse(rules, path)
    if status != 0:
        return status
    print(f"edcsc: {key} = {json.dumps(cleaned, ensure_ascii=False)}")
    return 0


def _theme_add(rules, path, args: argparse.Namespace) -> int:
    """Add one theme; duplicate names and bad ranges are refusals (exit 1)."""
    name = args.name.strip()
    if not name:
        return _diagnose(
            "theme name must not be empty",
            'pass a non-empty name (e.g. edcsc rules theme-add traffic '
            '--description "Routine traffic." --count 4)',
        )
    description = args.description.strip()
    if not description:
        return _diagnose(
            "theme description must not be empty",
            "pass a non-empty --description text",
        )
    lowered = name.lower()
    for existing in rules.themes:
        if existing.name.strip().lower() == lowered:
            return _diagnose(
                f"theme {name!r} already exists",
                "edit it with: edcsc rules theme-edit <name> ..., or remove "
                "it first with: edcsc rules theme-remove <name>",
            )

    lore = (args.lore or "").strip()
    if args.count is not None:
        if args.count < 0:
            return _diagnose(
                f"theme count must be a non-negative integer, got {args.count}",
                "pass 0 or greater with --count <n>",
            )
        theme = Theme(
            name=name,
            description=description,
            lore=lore,
            count=args.count,
            percent=None,
        )
    else:
        percent = _normalize_percent(args.percent)
        if not (0 < percent <= 100):
            return _diagnose(
                f"theme percent must be greater than 0 and at most 100, got "
                f"{_format_percent(percent)}",
                "pass --percent with a value from 0 (exclusive) to 100",
            )
        theme = Theme(
            name=name,
            description=description,
            lore=lore,
            count=None,
            percent=percent,
        )

    rules.themes.append(theme)
    status = _save_rules_or_refuse(rules, path)
    if status != 0:
        return status
    print(f"edcsc: added theme {name}")
    return 0


def _theme_edit(rules, path, args: argparse.Namespace) -> int:
    """Edit an existing theme in place, preserving declaration order.

    ``--count`` sets count and clears percent; ``--percent`` sets percent and
    clears count. At least one option must be supplied (checked before load).
    """
    needle = args.name.strip().lower()
    index = next(
        (
            position
            for position, theme in enumerate(rules.themes)
            if theme.name.strip().lower() == needle
        ),
        None,
    )
    if index is None:
        return _diagnose(
            f"no such theme: {args.name}",
            "list themes with: edcsc rules show",
        )

    # Validate every supplied value before mutating the in-memory theme.
    description = None
    if args.description is not None:
        description = args.description.strip()
        if not description:
            return _diagnose(
                "theme description must not be empty",
                "pass a non-empty --description text",
            )
    if args.count is not None and args.count < 0:
        return _diagnose(
            f"theme count must be a non-negative integer, got {args.count}",
            "pass 0 or greater with --count <n>",
        )
    percent = None
    if args.percent is not None:
        percent = _normalize_percent(args.percent)
        if not (0 < percent <= 100):
            return _diagnose(
                f"theme percent must be greater than 0 and at most 100, got "
                f"{_format_percent(percent)}",
                "pass --percent with a value from 0 (exclusive) to 100",
            )

    theme = rules.themes[index]
    if description is not None:
        theme.description = description
    if args.lore is not None:
        theme.lore = args.lore.strip()
    if args.count is not None:
        theme.count = args.count
        theme.percent = None
    elif args.percent is not None:
        theme.percent = percent
        theme.count = None

    status = _save_rules_or_refuse(rules, path)
    if status != 0:
        return status
    print(f"edcsc: edited theme {theme.name}")
    return 0


def _theme_remove(rules, path, name_arg: str) -> int:
    """Remove one theme by case-insensitive name; unknown is a refusal."""
    needle = name_arg.strip().lower()
    for index, theme in enumerate(rules.themes):
        if theme.name.strip().lower() == needle:
            del rules.themes[index]
            status = _save_rules_or_refuse(rules, path)
            if status != 0:
                return status
            print(f"edcsc: removed theme {theme.name}")
            return 0
    return _diagnose(
        f"no such theme: {name_arg}",
        "list themes with: edcsc rules show",
    )


def _targets(rules) -> int:
    """Print the resolved target table, or the aggregated plan problems."""
    problems = rules_problems(rules)
    if problems:
        for error, fix in problems:
            _diagnose(error, fix)
        return 1

    targets, errors = resolve_targets(rules)
    if errors:
        for error, fix in errors:
            _diagnose(error, fix)
        return 1

    for theme in rules.themes:
        target = targets[theme.name]
        if theme.count is not None:
            amount = f"count {theme.count}"
        else:
            amount = f"percent {_format_percent(theme.percent)}"
        print(f"edcsc: {theme.name}: {target} ({amount})")
    print(f"edcsc: total: {sum(targets.values())}/{rules.total_conversations}")
    return 0


def _rules(args: argparse.Namespace) -> int:
    """The rules handler: read-modify-write the rules file behind the CLI.

    The rules file path comes from :func:`config.rules_file_path` (the content
    root's ``context/space-chatter/`` folder), so tests pin
    ``EDCSC_CONTENT_ROOT`` to keep the state hermetic. Pure usage errors are
    rejected before the file is read; a corrupt file is a refusal:
    :class:`RulesError` becomes a stderr diagnosis and exit 1, never a
    traceback.
    """
    command = args.rules_command
    if command is None:
        return _rules_usage(
            "a subcommand is required (show, set, list-set, theme-add, "
            "theme-edit, theme-remove, targets)"
        )
    if command == "set" and args.key not in _SCALAR_KEYS:
        return _rules_usage(
            f"unknown scalar key {args.key!r} (expected one of "
            f"{', '.join(_SCALAR_KEYS)})"
        )
    if command == "list-set" and args.key not in LIST_KEYS:
        return _rules_usage(
            f"unknown list key {args.key!r} (expected one of "
            f"{', '.join(LIST_KEYS)})"
        )
    if command == "theme-edit" and (
        args.description is None
        and args.lore is None
        and args.count is None
        and args.percent is None
    ):
        return _rules_usage(
            "theme-edit requires at least one of --description, --lore, "
            "--count or --percent"
        )

    path = config.rules_file_path(os.environ)
    try:
        rules = load_rules(path)
    except RulesError as exc:
        print(f"edcsc: {exc}", file=sys.stderr)
        return 1

    if command == "show":
        print(json.dumps(rules.to_dict(), indent=2, ensure_ascii=False))
        return 0
    if command == "set":
        return _set_scalar(rules, path, args.key, args.value)
    if command == "list-set":
        return _list_set(rules, path, args.key, args.items)
    if command == "theme-add":
        return _theme_add(rules, path, args)
    if command == "theme-edit":
        return _theme_edit(rules, path, args)
    if command == "theme-remove":
        return _theme_remove(rules, path, args.name)
    if command == "targets":
        return _targets(rules)
    return _rules_usage(f"unknown rules subcommand {command!r}")


def cmd_rules(argv: list[str]) -> int:
    """The rules subcommand from a raw argv list, e.g. ``["rules", "show"]``.

    Parses with the CLI's own parser, so a bad flag exits 2 with the message
    on stderr and nothing on stdout. ``argv`` must name the rules subcommand;
    the parsed namespace is handed to :func:`_rules`.
    """
    args = build_parser().parse_args(argv)
    return _rules(args)


# ---------------------------------------------------------------------------
# events rules
# ---------------------------------------------------------------------------


def _events_usage(message: str) -> int:
    """Report an events usage error: message on stderr, exit 2, empty stdout."""
    print(f"edcsc events: {message}", file=sys.stderr)
    return 2


def _events_rules_usage(message: str) -> int:
    """Report an events rules usage error: stderr, exit 2, empty stdout."""
    print(f"edcsc events rules: {message}", file=sys.stderr)
    return 2


def _save_events_rules_or_refuse(rules, path) -> int:
    """``save_events_rules`` with an unwritable-state-dir diagnosis."""
    try:
        save_events_rules(path, rules)
    except OSError as exc:
        return _diagnose(
            f"cannot save the events rules file {path}: {exc}",
            "check that the content root and its context/station-events "
            "folder exist and are writable, then run the command again",
        )
    return 0


def _space_rules_refusal(exc: RulesError, path) -> int:
    """A corrupt shared Space Chatter rules refusal: error/fix naming it."""
    return _diagnose(
        f"{exc}",
        f"repair or remove the corrupt Space Chatter rules file {path}, then "
        f"configure the rules again with the edcsc rules commands (inspect "
        f"it with: edcsc.py rules show)",
    )


def _load_space_rules_or_refuse(path) -> tuple[object | None, int]:
    """``load_rules`` with the shared-file refusal diagnosis on RulesError."""
    try:
        return load_rules(path), 0
    except RulesError as exc:
        return None, _space_rules_refusal(exc, path)


def _save_space_rules_or_refuse(rules, path) -> int:
    """``save_rules`` with an unwritable-state-dir diagnosis."""
    try:
        save_rules(path, rules)
    except OSError as exc:
        return _diagnose(
            f"cannot save the Space Chatter rules file {path}: {exc}",
            "check that the content root and its context/space-chatter folder "
            "exist and are writable, then run the command again",
        )
    return 0


def _events_show(rules) -> int:
    """Print the merged events rules document in schema order, indent 2."""
    print(format_events_rules_json(rules), end="")
    return 0


def _events_set_scalar(rules, path, key: str, raw: str, space_path) -> int:
    """Apply one ``events rules set <key> <value>`` edit.

    ``replace_shipped`` and ``target_total`` edit the events rules file;
    ``canon_as_reality`` and ``language`` edit the shared Space Chatter rules
    file. Type failures are usage errors (exit 2); range and blank-value
    refusals are diagnosed refusals (exit 1) that leave the state file
    untouched.
    """
    if key in ("replace_shipped", "target_total"):
        if key == "replace_shipped":
            parsed_bool = _parse_bool(raw)
            if parsed_bool is None:
                return _events_rules_usage(
                    f"{key} expects true or false, got {raw!r}"
                )
            rules.replace_shipped = parsed_bool
        else:
            parsed_int = _parse_int(raw)
            if parsed_int is None:
                return _events_rules_usage(
                    f"target_total expects an integer, got {raw!r}"
                )
            if parsed_int < 0:
                return _diagnose(
                    f"target_total must be a non-negative integer, got "
                    f"{parsed_int}",
                    "pass 0 or a positive integer (e.g. edcsc.py events rules "
                    "set target_total 10)",
                )
            rules.target_total = parsed_int

        status = _save_events_rules_or_refuse(rules, path)
        if status != 0:
            return status
        shown = json.dumps(getattr(rules, key), ensure_ascii=False)
        print(f"edcsc: {key} = {shown}")
        return 0

    # Shared creative-direction keys live in the Space Chatter rules file.
    if key == "canon_as_reality":
        parsed_bool = _parse_bool(raw)
        if parsed_bool is None:
            return _events_rules_usage(
                f"{key} expects true or false, got {raw!r}"
            )
        shared, status = _load_space_rules_or_refuse(space_path)
        if status != 0:
            return status
        shared.canon_as_reality = parsed_bool
    else:  # language
        cleaned = raw.strip()
        if not cleaned:
            return _diagnose(
                "language must be a non-empty string",
                'pass a language name (e.g. edcsc.py events rules set '
                'language "English")',
            )
        shared, status = _load_space_rules_or_refuse(space_path)
        if status != 0:
            return status
        shared.language = cleaned

    status = _save_space_rules_or_refuse(shared, space_path)
    if status != 0:
        return status
    shown = json.dumps(getattr(shared, key), ensure_ascii=False)
    print(f"edcsc: {key} = {shown}")
    return 0


def _events_list_set(space_rules, space_path, key: str, items: list[str]) -> int:
    """Replace a shared list key in the Space Chatter rules file.

    Blank (empty or whitespace-only) items are refused (exit 1). Items are
    stored stripped of surrounding whitespace; no items clears the list.
    """
    cleaned: list[str] = []
    for item in items:
        if not item.strip():
            return _diagnose(
                f"{key} items must be non-empty strings, got {item!r}",
                f"pass one or more non-empty items (e.g. edcsc.py events "
                f"rules list-set {key} procedural dry) or none to clear "
                "the list",
            )
        cleaned.append(item.strip())
    setattr(space_rules, key, cleaned)

    status = _save_space_rules_or_refuse(space_rules, space_path)
    if status != 0:
        return status
    print(f"edcsc: {key} = {json.dumps(cleaned, ensure_ascii=False)}")
    return 0


def _events_target_add(
    rules, path, pattern_arg: str, count_arg: str
) -> int:
    """Append one target override; blank patterns and negative counts refuse."""
    pattern = pattern_arg.strip()
    if not pattern:
        return _diagnose(
            "target override pattern must not be empty",
            "pass a non-empty glob pattern (e.g. edcsc.py events rules "
            "target-add 'SocialSpace*' 12)",
        )
    count = _parse_int(count_arg)
    if count is None:
        return _events_rules_usage(
            f"target override count expects an integer, got {count_arg!r}"
        )
    if count < 0:
        return _diagnose(
            f"target override count must be a non-negative integer, got "
            f"{count}",
            "pass 0 or greater (e.g. edcsc.py events rules target-add "
            "'SocialSpace*' 12)",
        )

    rules.target_overrides.append(
        TargetOverride(pattern=pattern, count=count)
    )
    status = _save_events_rules_or_refuse(rules, path)
    if status != 0:
        return status
    print(f"edcsc: target override: {pattern} = {count}")
    return 0


def _events_target_remove(rules, path, pattern_arg: str) -> int:
    """Remove the first override whose pattern matches exactly."""
    pattern = pattern_arg.strip()
    for index, override in enumerate(rules.target_overrides):
        if override.pattern == pattern:
            del rules.target_overrides[index]
            status = _save_events_rules_or_refuse(rules, path)
            if status != 0:
                return status
            print(f"edcsc: removed target override: {override.pattern}")
            return 0
    return _diagnose(
        f"no such target override: {pattern_arg}",
        "list overrides with: edcsc.py events rules show",
    )


def _events_targets(rules, total_conversations=None) -> int:
    """Print the per-tag target table and the shared theme balance.

    Any tag-target problem or balance problem prints as ``error:``/``fix:``
    pairs and returns 1 with nothing on stdout.
    """
    targets, problems = resolve_events_targets(rules, OWNED_TAGS)
    if problems:
        for error, fix in problems:
            _diagnose(error, fix)
        return 1

    tag_count = 0
    phrase_total = 0
    for tag in OWNED_TAGS:
        target = targets[tag]
        if target > 0:
            tag_count += 1
        phrase_total += target

    quotas, balance_problems = resolve_events_theme_balance(
        rules, phrase_total, total_conversations=total_conversations
    )
    if balance_problems:
        for error, fix in balance_problems:
            _diagnose(error, fix)
        return 1

    for tag in OWNED_TAGS:
        target = targets[tag]
        pattern = matched_override(rules, tag)
        suffix = f"override: {pattern}" if pattern is not None else "default"
        print(f"edcsc: {tag}: {target} ({suffix})")
    print(f"edcsc: {tag_count} tag(s), {phrase_total} phrase(s)")
    for theme in rules.themes:
        quota = quotas[theme.name]
        if theme.count is not None:
            amount = f"count {theme.count}"
        else:
            amount = f"percent {_format_percent(theme.percent)}"
        print(f"edcsc: theme {theme.name}: {quota} phrase(s) ({amount})")
    print(f"edcsc: themed phrases: {sum(quotas.values())}/{phrase_total}")
    return 0


def _events_theme_add(space_rules, space_path, args: argparse.Namespace) -> int:
    """Add one shared theme to the Space Chatter rules file."""
    name = args.name.strip()
    if not name:
        return _diagnose(
            "theme name must not be empty",
            'pass a non-empty name (e.g. edcsc.py events rules theme-add '
            'station-life --description "Everyday station traffic." '
            "--count 4)",
        )
    description = args.description.strip()
    if not description:
        return _diagnose(
            "theme description must not be empty",
            "pass a non-empty --description text",
        )
    lowered = name.lower()
    for existing in space_rules.themes:
        if existing.name.strip().lower() == lowered:
            return _diagnose(
                f"theme {name!r} already exists",
                "edit it with: edcsc.py events rules theme-edit <name> ..., "
                "or remove it first with: edcsc.py events rules theme-remove "
                "<name>",
            )

    lore = (args.lore or "").strip()
    if args.count is not None:
        if args.count < 0:
            return _diagnose(
                f"theme count must be a non-negative integer, got {args.count}",
                "pass 0 or greater with --count <n>",
            )
        theme = Theme(
            name=name,
            description=description,
            lore=lore,
            count=args.count,
            percent=None,
        )
    else:
        percent = _normalize_percent(args.percent)
        if not (0 < percent <= 100):
            return _diagnose(
                f"theme percent must be greater than 0 and at most 100, got "
                f"{_format_percent(percent)}",
                "pass --percent with a value from 0 (exclusive) to 100",
            )
        theme = Theme(
            name=name,
            description=description,
            lore=lore,
            count=None,
            percent=percent,
        )

    space_rules.themes.append(theme)
    status = _save_space_rules_or_refuse(space_rules, space_path)
    if status != 0:
        return status
    print(f"edcsc: added theme: {name}")
    return 0


def _events_theme_edit(
    space_rules, space_path, args: argparse.Namespace
) -> int:
    """Edit an existing shared theme in place, preserving declaration order."""
    needle = args.name.strip().lower()
    index = next(
        (
            position
            for position, theme in enumerate(space_rules.themes)
            if theme.name.strip().lower() == needle
        ),
        None,
    )
    if index is None:
        return _diagnose(
            f"no such theme: {args.name}",
            "list themes with: edcsc.py events rules show",
        )

    description = None
    if args.description is not None:
        description = args.description.strip()
        if not description:
            return _diagnose(
                "theme description must not be empty",
                "pass a non-empty --description text",
            )
    if args.count is not None and args.count < 0:
        return _diagnose(
            f"theme count must be a non-negative integer, got {args.count}",
            "pass 0 or greater with --count <n>",
        )
    percent = None
    if args.percent is not None:
        percent = _normalize_percent(args.percent)
        if not (0 < percent <= 100):
            return _diagnose(
                f"theme percent must be greater than 0 and at most 100, got "
                f"{_format_percent(percent)}",
                "pass --percent with a value from 0 (exclusive) to 100",
            )

    theme = space_rules.themes[index]
    if description is not None:
        theme.description = description
    if args.lore is not None:
        theme.lore = args.lore.strip()
    if args.count is not None:
        theme.count = args.count
        theme.percent = None
    elif args.percent is not None:
        theme.percent = percent
        theme.count = None

    status = _save_space_rules_or_refuse(space_rules, space_path)
    if status != 0:
        return status
    print(f"edcsc: updated theme: {theme.name}")
    return 0


def _events_theme_remove(space_rules, space_path, name_arg: str) -> int:
    """Remove one shared theme by case-insensitive name."""
    needle = name_arg.strip().lower()
    for index, theme in enumerate(space_rules.themes):
        if theme.name.strip().lower() == needle:
            del space_rules.themes[index]
            status = _save_space_rules_or_refuse(space_rules, space_path)
            if status != 0:
                return status
            print(f"edcsc: removed theme: {theme.name}")
            return 0
    return _diagnose(
        f"no such theme: {name_arg}",
        "list themes with: edcsc.py events rules show",
    )


def _events_rules(args: argparse.Namespace) -> int:
    """The events rules handler: merged load, events/shared-aware edits.

    The events file path comes from :func:`config.events_rules_file_path` and
    the shared Space Chatter rules file from :func:`config.rules_file_path`.
    Pure usage errors are rejected before either file is read; a corrupt
    events file is ``edcsc: <error>`` (exit 1) and a corrupt shared Space
    Chatter rules file is an ``error:``/``fix:`` refusal (exit 1), never a
    traceback. Commands for shared keys edit the Space Chatter rules file
    through its own serialisation, preserving every other Space Chatter key.
    """
    command = args.events_rules_command
    if command is None:
        return _events_rules_usage(
            "a subcommand is required (show, set, list-set, target-add, "
            "target-remove, targets, theme-add, theme-edit, theme-remove)"
        )
    if command == "set" and args.key not in EVENTS_SCALAR_KEYS:
        return _events_rules_usage(
            f"unknown scalar key {args.key!r} (expected one of "
            f"{', '.join(EVENTS_SCALAR_KEYS)})"
        )
    if command == "list-set" and args.key not in EVENTS_LIST_KEYS:
        return _events_rules_usage(
            f"unknown list key {args.key!r} (expected one of "
            f"{', '.join(EVENTS_LIST_KEYS)})"
        )
    if command == "theme-edit" and (
        args.description is None
        and args.lore is None
        and args.count is None
        and args.percent is None
    ):
        return _events_rules_usage(
            "theme-edit requires at least one of --description, --lore, "
            "--count or --percent"
        )

    path = config.events_rules_file_path(os.environ)
    space_path = config.rules_file_path(os.environ)
    space_rules, status = _load_space_rules_or_refuse(space_path)
    if status != 0:
        return status
    try:
        rules = load_events_rules(path, space_rules_path=space_path)
    except EventsRulesError as exc:
        print(f"edcsc: {exc}", file=sys.stderr)
        return 1
    except RulesError as exc:
        return _space_rules_refusal(exc, space_path)

    if command == "show":
        return _events_show(rules)
    if command == "set":
        return _events_set_scalar(
            rules, path, args.key, args.value, space_path
        )
    if command == "list-set":
        return _events_list_set(space_rules, space_path, args.key, args.items)
    if command == "target-add":
        return _events_target_add(rules, path, args.pattern, args.count)
    if command == "target-remove":
        return _events_target_remove(rules, path, args.pattern)
    if command == "targets":
        return _events_targets(rules, space_rules.total_conversations)
    if command == "theme-add":
        return _events_theme_add(space_rules, space_path, args)
    if command == "theme-edit":
        return _events_theme_edit(space_rules, space_path, args)
    if command == "theme-remove":
        return _events_theme_remove(space_rules, space_path, args.name)
    return _events_rules_usage(f"unknown events rules subcommand {command!r}")


def _events_validate(args: argparse.Namespace) -> int:
    """The events validate handler: check a station-events file.

    The target is the generated events family file by default — the file this
    skill authors — or the live SpeechExtensions custom file with ``--live``.
    Exit 1 when any error-level finding exists, 0 when clean (warnings alone
    do not fail). A missing target file validates as empty text; bytes that
    are not valid UTF-8 are an error-level ``encoding`` finding; a corrupt
    events rules file prints any accumulated findings and then the
    ``edcsc:`` diagnosis, exit 1; a corrupt shared Space Chatter rules file is
    an ``error:``/``fix:`` refusal (exit 1).
    """
    env = dict(os.environ)
    findings: list[Finding] = []

    live = bool(getattr(args, "live", False))
    target = (
        config.speech_extensions_custom_file_path(env)
        if live
        else config.events_family_file_path(env)
    )
    text: str | None = None
    try:
        text = target.read_text(encoding="utf-8-sig")
    except FileNotFoundError:
        text = ""  # a missing file validates as empty text
    except OSError as exc:
        return _diagnose(
            f"cannot read the station-events file {target}: {exc}",
            "check that the station-events file path exists and is readable, "
            "then run events validate again",
        )
    except UnicodeDecodeError as exc:
        findings.append(
            Finding("error", "encoding", f"{target} is not valid UTF-8: {exc}")
        )

    space_path = config.rules_file_path(env)
    try:
        rules = load_events_rules(
            config.events_rules_file_path(env),
            space_rules_path=space_path,
        )
    except EventsRulesError as exc:
        for finding in findings:
            print(f"{finding.level}: {finding.message}", file=sys.stderr)
        print(f"edcsc: {exc}", file=sys.stderr)
        return 1
    except RulesError as exc:
        for finding in findings:
            print(f"{finding.level}: {finding.message}", file=sys.stderr)
        return _space_rules_refusal(exc, space_path)

    master_tokens, master_voices, master_present = master_event_observations(
        config.speech_extensions_master_file_path(env)
    )
    if text is not None:
        findings.extend(
            validate_events_content(
                text,
                rules,
                master_tokens=master_tokens,
                master_voices=master_voices,
                master_present=master_present,
                live=live,
            )
        )

    for finding in findings:
        print(f"{finding.level}: {finding.message}", file=sys.stderr)
    return 1 if any(f.level == "error" for f in findings) else 0


def _events_content(args: argparse.Namespace) -> int:
    """The events content handler: print the generated events content JSON.

    A missing family file is a valid empty result (exit 0, ``present: false``);
    parse findings print as ``error:`` lines on stderr and exit 1 with empty
    stdout; an unreadable or undecodable file is diagnosed without a
    traceback.
    """
    env = dict(os.environ)
    try:
        result = read_events_content(config.events_family_file_path(env))
    except EventsContentError as exc:
        for finding in exc.findings:
            print(f"{finding.level}: {finding.message}", file=sys.stderr)
        return 1
    except (OSError, UnicodeDecodeError) as exc:
        return _diagnose(
            f"cannot read the generated station-events family file: {exc}",
            "check the generated station-events family file path and its "
            "permissions, then run content again",
        )

    document = {
        "present": result.present,
        "family_path": str(result.family_path),
        "blocks": [
            {
                "tag": block.tag,
                "lines": block.lines,
                "provenance": block.provenance,
            }
            for block in result.blocks
        ],
        "tags": result.tags,
    }
    print(json.dumps(document, indent=2, ensure_ascii=False))
    return 0


def _events_write(args: argparse.Namespace) -> int:
    """The events write handler: validate the payload and write the family.

    Exit 0 on success; 1 on refusal — an unreadable or non-JSON payload, a
    corrupt events rules file, an invalid payload or rendered content
    (aggregated ``error:``/``fix:`` lines on stderr), or an unwritable target,
    never a traceback; 2 on usage error (argparse owns the required
    ``--payload`` flag). Nothing is written on any refusal. After the family
    file is written, ``generated/README.md`` is refreshed byte-identically.
    """
    raw = _read_payload(args.payload)
    if raw is None:
        return 1
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as exc:
        print(f"error: the payload is not valid JSON: {exc}", file=sys.stderr)
        print(
            'fix: the payload must be a JSON object with a "blocks" list '
            'and an optional "provenance" object',
            file=sys.stderr,
        )
        return 1

    env = dict(os.environ)
    space_path = config.rules_file_path(env)
    try:
        rules = load_events_rules(
            config.events_rules_file_path(env),
            space_rules_path=space_path,
        )
    except EventsRulesError as exc:
        print(f"error: {exc}", file=sys.stderr)
        print(
            "fix: repair or remove the events rules file, then configure the "
            "rules again with the edcsc events rules commands",
            file=sys.stderr,
        )
        return 1
    except RulesError as exc:
        return _space_rules_refusal(exc, space_path)

    master_tokens, master_voices, master_present = master_event_observations(
        config.speech_extensions_master_file_path(env)
    )
    try:
        result = write_events_content(
            payload,
            family_path=config.events_family_file_path(env),
            rules=rules,
            master_tokens=master_tokens,
            master_voices=master_voices,
            master_present=master_present,
            default_prompted_by=config.commander_name(env),
            version=__version__,
        )
    except EventsPayloadError as exc:
        for error, fix in exc.errors:
            _diagnose(error, fix)
        return 1
    except (OSError, UnicodeDecodeError) as exc:
        return _diagnose(
            f"cannot write the generated station-events family file: {exc}",
            "check the content root and its generated/ and "
            "context/station-events folders, then write again",
        )

    try:
        refresh_generated_readme(config.generated_readme_path(env))
    except OSError as exc:
        return _diagnose(
            f"cannot refresh generated/README.md: {exc}",
            "check the content root and its generated/ folder, then write "
            "again",
        )

    phrase_count = sum(result.tags.values())
    print(
        f"edcsc: wrote {result.blocks_written} tag block(s), "
        f"{phrase_count} phrase(s); file: {result.file_path}"
    )
    return 0


def _events_push(args: argparse.Namespace) -> int:
    """The events push handler: re-validate the family file and deploy it.

    Refuses (exit 1, ``error:``/``fix:`` on stderr) when the generated
    station-events family file is missing, unreadable or not UTF-8, the
    events rules file is corrupt, or :func:`validate_events_content` reports
    any error-level finding (findings print first, then the refusal
    diagnosis). Those refusals happen before :func:`push_events_family`, so
    the live file and any runtime repository stay untouched. On success one
    summary line prints to stdout: unchanged, runtime commit, auto-commit
    disabled, backup, or no previous live content.
    """
    env = dict(os.environ)
    family = config.events_family_file_path(env)
    live = config.speech_extensions_custom_file_path(env)

    if not family.is_file():
        return _diagnose(
            f"generated station-events family file not found: {family}",
            "run edcsc events write --payload <file> first to generate the "
            "station-events family file, then push",
        )
    try:
        raw = family.read_bytes()
    except OSError as exc:
        return _diagnose(
            f"cannot read the generated station-events family file {family}: "
            f"{exc}",
            "check the generated station-events family file path and its "
            "permissions, then push again",
        )
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        return _diagnose(
            f"the generated station-events family file {family} is not valid "
            f"UTF-8: {exc}",
            "regenerate the station-events family file with edcsc events "
            "write so it is UTF-8, then push",
        )

    space_path = config.rules_file_path(env)
    try:
        rules = load_events_rules(
            config.events_rules_file_path(env),
            space_rules_path=space_path,
        )
    except EventsRulesError as exc:
        return _diagnose(
            f"{exc}",
            "repair or remove the events rules file, then configure the "
            "rules again with the edcsc events rules commands",
        )
    except RulesError as exc:
        return _space_rules_refusal(exc, space_path)

    master_tokens, master_voices, master_present = master_event_observations(
        config.speech_extensions_master_file_path(env)
    )
    findings = validate_events_content(
        text,
        rules,
        master_tokens=master_tokens,
        master_voices=master_voices,
        master_present=master_present,
        live=False,
    )
    if any(finding.level == "error" for finding in findings):
        for finding in findings:
            print(f"{finding.level}: {finding.message}", file=sys.stderr)
        return _diagnose(
            "refusing to push: the generated station-events family file does "
            "not validate",
            "fix the findings above (edit the payload and rerun edcsc events "
            "write, or adjust the events rules), then validate and push again",
        )

    try:
        result = push_events_family(
            family,
            live,
            config.state_dir(env),
            auto_commit=config.auto_commit(env),
            co_author=getattr(args, "co_author", None),
        )
    except PushError as exc:
        return _diagnose(exc.error, exc.fix)
    except (OSError, UnicodeDecodeError) as exc:
        return _diagnose(
            f"cannot push the generated station-events family file to {live}: "
            f"{exc}",
            "check that the EDCoPilot root and its User custom files folder "
            "exist and are writable, close EDCoPilot, then push again",
        )

    if result.unchanged:
        print(
            f"edcsc: live station-events blocks already up to date "
            f"({result.blocks_written} block(s)); no backup or commit"
        )
    elif result.runtime_repo:
        if result.commit_hash is not None:
            print(
                f"edcsc: pushed {result.blocks_written} tag block(s); runtime "
                f"commit: {result.commit_hash}"
            )
        else:
            print(
                f"edcsc: pushed {result.blocks_written} tag block(s); "
                "auto-commit disabled: commit the live file in the runtime "
                "repository"
            )
    elif result.backup_path is not None:
        print(
            f"edcsc: pushed {result.blocks_written} tag block(s); backup: "
            f"{result.backup_path}"
        )
    else:
        print(
            f"edcsc: pushed {result.blocks_written} tag block(s); no previous "
            "live content to back up"
        )
    return 0


def _events_status_rules_line(env) -> str:
    """One prose line describing the merged events rules state."""
    rules_path = config.events_rules_file_path(env)
    space_path = config.rules_file_path(env)
    try:
        rules = load_events_rules(rules_path, space_rules_path=space_path)
    except (EventsRulesError, RulesError) as exc:
        return f"events rules: invalid ({rules_path}): {exc}"
    if not rules_path.is_file():
        return f"events rules: not configured ({rules_path})"
    problems = events_rules_problems(rules, OWNED_TAGS)
    if problems:
        return f"events rules: invalid ({rules_path}): {problems[0][0]}"
    targeted = sum(
        1
        for tag in OWNED_TAGS
        if (effective_target(rules, tag) or 0) > 0
    )
    overrides = len(rules.target_overrides)
    mode = "replace" if rules.replace_shipped else "supplement"
    return (
        f"events rules: configured ({targeted} tag(s) targeted, "
        f"{overrides} override(s), {mode})"
    )


def _events_status_generated_line(env) -> str:
    """One prose line describing the generated events family file."""
    family_path = config.events_family_file_path(env)
    try:
        result = read_events_content(family_path)
    except EventsContentError as exc:
        first = exc.findings[0].message if exc.findings else "unparseable"
        return f"events generated: invalid ({family_path}): {first}"
    except (OSError, UnicodeDecodeError) as exc:
        return f"events generated: invalid ({family_path}): {exc}"
    if not result.present:
        return f"events generated: missing ({family_path})"
    phrases = sum(result.tags.values())
    return (
        f"events generated: {len(result.blocks)} tag(s), "
        f"{phrases} phrase(s)"
    )


def _live_attributed_renderings(
    live_text: str,
) -> tuple[dict[str, list[str]], bool]:
    """The live file's owned-tag blocks attributed to this skill.

    Returns ``(renderings, conflict)``. ``conflict`` is true when an
    owned-tag block in live lacks this skill's attribution or the same owned
    tag appears more than once.
    """
    parsed = parse_events_file(live_text, live=True)
    renderings: dict[str, list[str]] = {}
    conflict = False
    for block in parsed.blocks:
        if not block.known:
            continue
        attribution = block.attribution
        if (
            block.attribution_state != "valid"
            or attribution is None
            or attribution.skill != ATTRIBUTION_SKILL
        ):
            conflict = True
            continue
        if block.tag in renderings:
            conflict = True
            continue
        rendering = list(
            render_attribution(
                attribution.prompted_by,
                attribution.model,
                attribution.thinking_level,
                attribution.version,
            )
        )
        rendering.append(f"@{block.tag}")
        rendering.extend(line for _, line in block.content_lines)
        renderings[block.tag] = rendering
    return renderings, conflict


def _events_status_live_line(env) -> str:
    """One prose line comparing the live SpeechExtensions file with the family."""
    live_path = config.speech_extensions_custom_file_path(env)
    family_path = config.events_family_file_path(env)
    try:
        live_bytes = live_path.read_bytes()
    except OSError:
        return f"events live: missing ({live_path})"
    try:
        live_text = live_bytes.decode("utf-8-sig")
    except UnicodeDecodeError:
        return "events live: differs from generated"
    try:
        family_bytes = family_path.read_bytes()
    except OSError:
        return "events live: differs from generated"
    try:
        family_text = family_bytes.decode("utf-8-sig")
    except UnicodeDecodeError:
        return "events live: differs from generated"
    try:
        if parse_events_file(family_text).findings:
            return "events live: differs from generated"
        family_map = _family_renderings(family_text)
        live_map, conflict = _live_attributed_renderings(live_text)
    except Exception:
        return "events live: differs from generated"
    if conflict or family_map != live_map:
        return "events live: differs from generated"
    return f"events live: in sync with generated ({len(family_map)} block(s))"


def _events_status(args: argparse.Namespace) -> int:
    """The events status handler: five prose lines, always exit 0.

    Corrupt rules, invalid generated files and unreadable or conflicting live
    content are reported in their own line instead of failing the command, so
    resume and diagnosis never depend on healthy state.
    """
    env = dict(os.environ)
    print(
        f"content root: {config.content_root(env)} "
        f"(source: {config.content_root_source(env)})"
    )
    print(
        f"edcopilot root: {config.edcopilot_root(env)} "
        f"(source: {config.edcopilot_root_source(env)})"
    )
    print(_events_status_rules_line(env))
    print(_events_status_generated_line(env))
    print(_events_status_live_line(env))
    return 0


def _events(args: argparse.Namespace) -> int:
    """The events handler: dispatch to the nested events subcommands."""
    command = args.events_command
    if command is None:
        return _events_usage(
            "a subcommand is required (rules, validate, content, write, "
            "push, status)"
        )
    if command == "rules":
        return _events_rules(args)
    if command == "validate":
        return _events_validate(args)
    if command == "content":
        return _events_content(args)
    if command == "write":
        return _events_write(args)
    if command == "push":
        return _events_push(args)
    if command == "status":
        return _events_status(args)
    return _events_usage(f"unknown events subcommand {command!r}")


# ---------------------------------------------------------------------------
# validate
# ---------------------------------------------------------------------------


def _validate(args: argparse.Namespace) -> int:
    """The validate handler: check a chatter file, print findings to stderr.

    The target is the generated family file by default — the file this skill
    authors — or the live custom file with ``--live``, the file EDCoPilot
    actually loads. Exit 1 when any error-level finding exists, 0 when clean
    (warnings alone do not fail); usage errors exit 2 via argparse. Every read
    is ``utf-8-sig`` so a BOM is tolerated, not a finding. A missing target
    file validates as empty text; bytes that are not valid UTF-8 are an
    error-level ``encoding`` finding and parsing is skipped.
    """
    env = dict(os.environ)
    findings: list[Finding] = []

    target = (
        config.custom_file_path(env)
        if getattr(args, "live", False)
        else config.family_file_path(env)
    )
    text: str | None = None
    try:
        text = target.read_text(encoding="utf-8-sig")
    except OSError:
        text = ""  # a missing file validates as empty text
    except UnicodeDecodeError as exc:
        findings.append(
            Finding("error", "encoding", f"{target} is not valid UTF-8: {exc}")
        )

    try:
        rules = load_rules(config.rules_file_path(env))
    except RulesError as exc:
        # Nothing may be silently dropped: the accumulated findings (e.g. an
        # encoding error) print before the refusal diagnosis.
        for finding in findings:
            print(f"{finding.level}: {finding.message}", file=sys.stderr)
        print(f"edcsc: {exc}", file=sys.stderr)
        return 1

    master_tokens, master_present = master_token_inventory(
        config.master_file_path(env)
    )
    manifest = None
    try:
        manifest = load_manifest(config.manifest_file_path(env))
    except ManifestError as exc:
        findings.append(Finding("error", "manifest_invalid", f"{exc}"))
        manifest = None

    if text is not None:
        findings.extend(
            validate_content(
                text,
                rules,
                master_tokens=master_tokens,
                master_present=master_present,
                manifest=manifest,
                live=bool(getattr(args, "live", False)),
            )
        )

    for finding in findings:
        print(f"{finding.level}: {finding.message}", file=sys.stderr)
    return 1 if any(f.level == "error" for f in findings) else 0


def cmd_validate(argv: list[str]) -> int:
    """The validate subcommand from a raw argv list, e.g. ``["validate"]``.

    Parses with the CLI's own parser, so a bad flag exits 2 with the message
    on stderr and nothing on stdout. ``argv`` must name the validate
    subcommand; the parsed namespace is handed to :func:`_validate`.
    """
    args = build_parser().parse_args(argv)
    return _validate(args)


# ---------------------------------------------------------------------------
# write and content
# ---------------------------------------------------------------------------


def _read_payload(source: str) -> str | None:
    """The payload text from ``source``: a file path, or ``-`` for stdin.

    Returns None after printing an ``error:``/``fix:`` refusal when the
    source cannot be read or decoded, so the caller exits 1 without a
    traceback. The file read uses ``utf-8-sig`` so a BOM-prefixed payload
    (common from Windows PowerShell) is accepted; undecodable bytes on either
    path take the same refusal.
    """
    try:
        if source == "-":
            return sys.stdin.read()
        return Path(source).read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as exc:
        print(f"error: cannot read the payload: {exc}", file=sys.stderr)
        print(
            f"fix: check that {source!r} exists and is readable "
            "(or pass - to read the payload from stdin)",
            file=sys.stderr,
        )
        return None


def _write(args: argparse.Namespace) -> int:
    """The write handler: validate the payload, write family + manifest.

    Exit 0 on success; 1 on refusal — an unreadable or non-JSON payload, a
    corrupt rules file, an invalid payload or rendered content (aggregated
    ``error:``/``fix:`` lines on stderr), or an unwritable target, never a
    traceback; 2 on usage error (argparse owns the required ``--payload``
    flag). Nothing is written on any refusal. After the family and manifest
    are written, ``generated/README.md`` is refreshed byte-identically from
    the shared template asset.
    """
    raw = _read_payload(args.payload)
    if raw is None:
        return 1
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as exc:
        print(f"error: the payload is not valid JSON: {exc}", file=sys.stderr)
        print(
            'fix: the payload must be a JSON object with a "blocks" list '
            'and an optional "provenance" object',
            file=sys.stderr,
        )
        return 1

    env = dict(os.environ)
    try:
        rules = load_rules(config.rules_file_path(env))
    except RulesError as exc:
        print(f"error: {exc}", file=sys.stderr)
        print(
            "fix: repair or remove the rules file, then configure the rules "
            "again with the edcsc rules commands",
            file=sys.stderr,
        )
        return 1

    master_tokens, master_present = master_token_inventory(
        config.master_file_path(env)
    )
    try:
        result = write_content(
            payload,
            family_path=config.family_file_path(env),
            manifest_path=config.manifest_file_path(env),
            rules=rules,
            master_tokens=master_tokens,
            master_present=master_present,
            default_prompted_by=config.commander_name(env),
        )
    except PayloadError as exc:
        for error, fix in exc.errors:
            _diagnose(error, fix)
        return 1
    except (OSError, UnicodeDecodeError) as exc:
        print(
            f"error: cannot write the generated content: {exc}",
            file=sys.stderr,
        )
        print(
            "fix: check the content root and its generated/ and "
            "context/space-chatter folders, then write again",
            file=sys.stderr,
        )
        return 1

    try:
        refresh_generated_readme(config.generated_readme_path(env))
    except OSError as exc:
        print(
            f"error: cannot refresh generated/README.md: {exc}",
            file=sys.stderr,
        )
        print(
            "fix: check the content root and its generated/ folder, then "
            "write again",
            file=sys.stderr,
        )
        return 1

    print(
        f"edcsc: wrote {result.blocks_written} conversation(s) across "
        f"{len(result.themes)} theme(s); file: {result.file_path}; "
        f"manifest: {result.manifest_path}"
    )
    return 0


def cmd_write(argv: list[str]) -> int:
    """The write subcommand from a raw argv list, e.g. ``["write", ...]``.

    Parses with the CLI's own parser, so a bad flag exits 2 with the message
    on stderr and nothing on stdout. ``argv`` must name the write subcommand;
    the parsed namespace is handed to :func:`_write`.
    """
    args = build_parser().parse_args(argv)
    return _write(args)


def _content(args: argparse.Namespace) -> int:
    """The content handler: print the generated content as one JSON document.

    The document has ``present``, ``family_path``, ``blocks`` (each with
    ``theme``, ``lines`` and ``provenance``), ``themes`` and
    ``manifest_synced``. A missing family file is a valid empty result
    (exit 0, ``present: false``); parse errors print their findings as
    ``error:`` lines on stderr and exit 1 with empty stdout.
    """
    env = dict(os.environ)
    try:
        result = read_content(
            config.family_file_path(env), config.manifest_file_path(env)
        )
    except ContentError as exc:
        for finding in exc.findings:
            print(
                f"{finding.level}: {finding.message}", file=sys.stderr
            )
        return 1
    except (OSError, UnicodeDecodeError) as exc:
        print(
            f"error: cannot read the generated family file: {exc}",
            file=sys.stderr,
        )
        print(
            "fix: check the generated family file path and its permissions, "
            "then run content again",
            file=sys.stderr,
        )
        return 1

    document = {
        "present": result.present,
        "family_path": str(result.family_path),
        "blocks": [
            {
                "theme": block.theme,
                "lines": block.lines,
                "provenance": block.provenance,
            }
            for block in result.blocks
        ],
        "themes": result.themes,
        "manifest_synced": result.manifest_synced,
    }
    print(json.dumps(document, indent=2, ensure_ascii=False))
    return 0


def cmd_content(argv: list[str]) -> int:
    """The content subcommand from a raw argv list, e.g. ``["content"]``.

    Parses with the CLI's own parser, so a bad flag exits 2 with the message
    on stderr and nothing on stdout. ``argv`` must name the content
    subcommand; the parsed namespace is handed to :func:`_content`.
    """
    args = build_parser().parse_args(argv)
    return _content(args)


# ---------------------------------------------------------------------------
# push
# ---------------------------------------------------------------------------


def _push(args: argparse.Namespace) -> int:
    """The push handler: validate the family file, deploy, commit or back up.

    Refuses (exit 1, ``error:``/``fix:`` on stderr) when the generated family
    file is missing or not UTF-8, the rules file is corrupt, the manifest is
    corrupt, or :func:`validate_content` reports any error-level finding
    (findings print first, then the refusal diagnosis). Those validation
    refusals happen before :func:`push_family`, so the live file and any git
    repository stay untouched with no backup. :class:`PushError` refusals
    from the runtime-repository path (dirty tree, missing/blank/multiline
    ``--co-author``) are diagnosed the same way. Warnings alone do not block
    a push. On success the family bytes replace the live custom file verbatim
    and one summary line prints to stdout: unchanged, runtime commit,
    auto-commit disabled, backup, or no previous live content.
    """
    env = dict(os.environ)
    family = config.family_file_path(env)
    live = config.custom_file_path(env)

    if not family.is_file():
        return _diagnose(
            f"generated family file not found: {family}",
            "run edcsc write --payload <file> first to generate the family "
            "file, then push",
        )
    try:
        raw = family.read_bytes()
    except OSError as exc:
        return _diagnose(
            f"cannot read the generated family file {family}: {exc}",
            "check the generated family file path and its permissions, then "
            "push again",
        )
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        return _diagnose(
            f"the generated family file {family} is not valid UTF-8: {exc}",
            "regenerate the family file with edcsc write so it is UTF-8, "
            "then push",
        )

    try:
        rules = load_rules(config.rules_file_path(env))
    except RulesError as exc:
        return _diagnose(
            f"{exc}",
            "repair or remove the rules file, then configure the rules again "
            "with the edcsc rules commands",
        )
    try:
        manifest = load_manifest(config.manifest_file_path(env))
    except ManifestError as exc:
        return _diagnose(
            f"{exc}",
            "repair or regenerate the manifest by running edcsc write again, "
            "then push",
        )

    master_tokens, master_present = master_token_inventory(
        config.master_file_path(env)
    )
    findings = validate_content(
        text,
        rules,
        master_tokens=master_tokens,
        master_present=master_present,
        manifest=manifest,
        live=False,
    )
    if any(finding.level == "error" for finding in findings):
        for finding in findings:
            print(f"{finding.level}: {finding.message}", file=sys.stderr)
        return _diagnose(
            "refusing to push: the generated family file does not validate",
            "fix the findings above (edit the payload and rerun edcsc write, "
            "or adjust the rules), then validate and push again",
        )

    conversations = len(parse_space_chatter(text).blocks)
    try:
        result = push_family(
            family,
            live,
            config.state_dir(env),
            auto_commit=config.auto_commit(env),
            co_author=getattr(args, "co_author", None),
        )
    except PushError as exc:
        return _diagnose(exc.error, exc.fix)
    except OSError as exc:
        return _diagnose(
            f"cannot push the generated family file to {live}: {exc}",
            "check that the EDCoPilot root and its User custom files folder "
            "exist and are writable, close EDCoPilot, then push again",
        )

    if result.unchanged:
        print(
            f"edcsc: live file already up to date ({conversations} "
            "conversation(s)); no backup or commit"
        )
    elif result.runtime_repo:
        if result.commit_hash is not None:
            print(
                f"edcsc: pushed {conversations} conversation(s); runtime "
                f"commit: {result.commit_hash}"
            )
        else:
            print(
                f"edcsc: pushed {conversations} conversation(s); auto-commit "
                "disabled: commit the live file in the runtime repository"
            )
    elif result.backup_path is not None:
        print(
            f"edcsc: pushed {conversations} conversation(s); backup: "
            f"{result.backup_path}"
        )
    else:
        print(
            f"edcsc: pushed {conversations} conversation(s); no previous live "
            "content to back up"
        )
    return 0


def cmd_push(argv: list[str]) -> int:
    """The push subcommand from a raw argv list, e.g. ``["push"]``.

    Parses with the CLI's own parser, so a bad flag exits 2 with the message
    on stderr and nothing on stdout. ``argv`` must name the push subcommand;
    the parsed namespace is handed to :func:`_push`.
    """
    args = build_parser().parse_args(argv)
    return _push(args)


# ---------------------------------------------------------------------------
# status
# ---------------------------------------------------------------------------


def _status_rules_line(env) -> str:
    """One prose line describing the rules state at the rules file path."""
    rules_path = config.rules_file_path(env)
    if not rules_path.is_file():
        return f"rules: not configured ({rules_path})"
    try:
        rules = load_rules(rules_path)
    except RulesError as exc:
        return f"rules: invalid ({rules_path}): {exc}"
    problems = rules_problems(rules)
    if problems:
        return f"rules: invalid ({rules_path}): {problems[0][0]}"
    return (
        f"rules: configured ({rules.total_conversations} conversation(s), "
        f"{len(rules.themes)} theme(s), turns {rules.min_turns}-"
        f"{rules.max_turns})"
    )


def _status_generated_line(env) -> str:
    """One prose line describing the generated family file and its manifest."""
    try:
        result = read_content(
            config.family_file_path(env), config.manifest_file_path(env)
        )
    except ContentError as exc:
        first = exc.findings[0].message if exc.findings else "unparseable"
        return f"generated: invalid ({first})"
    except (OSError, UnicodeDecodeError) as exc:
        return f"generated: invalid ({exc})"
    if not result.present:
        return "generated: missing"
    synced = "synced" if result.manifest_synced else "unsynced"
    return (
        f"generated: {len(result.blocks)} conversation(s), "
        f"manifest {synced}"
    )


def _status_live_line(env) -> str:
    """One prose line comparing the live custom file with the generated file."""
    try:
        live_bytes = config.custom_file_path(env).read_bytes()
    except OSError:
        return "live: missing"
    try:
        family_bytes = config.family_file_path(env).read_bytes()
    except OSError:
        return "live: differs from generated"
    if live_bytes == family_bytes:
        return "live: identical to generated"
    return "live: differs from generated"


def _status(args: argparse.Namespace) -> int:
    """The status handler: a five-line prose state summary, always exit 0.

    Corrupt rules or manifest state and invalid generated files are reported
    in their line instead of failing the command, so resume and diagnosis
    never depend on a healthy state.
    """
    env = dict(os.environ)
    print(f"content root: {config.content_root(env)}")
    print(f"edcopilot root: {config.edcopilot_root(env)}")
    print(_status_rules_line(env))
    print(_status_generated_line(env))
    print(_status_live_line(env))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="edcsc",
        description="EDCoPilot station space-chatter commands",
        epilog="Exit codes: 0 success, 1 refused/findings, 2 usage error.",
    )
    subparsers = parser.add_subparsers(
        dest="command",
        metavar="<command>",
        help="Available commands; each one's --help documents its flags",
    )

    doctor_parser = subparsers.add_parser(
        "doctor",
        help="Check the environment, roots and state files (OK/FAIL/WARN lines)",
    )
    doctor_parser.set_defaults(func=_doctor)

    rules_parser = subparsers.add_parser(
        "rules", help="Show and edit the space-chatter rules file"
    )
    rules_parser.set_defaults(func=_rules)
    rules_subs = rules_parser.add_subparsers(
        dest="rules_command", metavar="<subcommand>"
    )

    rules_subs.add_parser("show", help="Print the rules JSON")

    set_parser = rules_subs.add_parser("set", help="Set one scalar rules key")
    set_parser.add_argument("key")
    set_parser.add_argument("value")

    list_set_parser = rules_subs.add_parser(
        "list-set",
        help="Replace a list key with the given items (no items clears it)",
    )
    list_set_parser.add_argument("key")
    list_set_parser.add_argument("items", nargs="*")

    theme_add_parser = rules_subs.add_parser(
        "theme-add", help="Add a theme target (count or percent)"
    )
    theme_add_parser.add_argument("name")
    theme_add_parser.add_argument("--description", required=True)
    theme_add_parser.add_argument("--lore", default=None)
    add_amount = theme_add_parser.add_mutually_exclusive_group(required=True)
    add_amount.add_argument("--count", type=int)
    add_amount.add_argument("--percent", type=float)

    theme_edit_parser = rules_subs.add_parser(
        "theme-edit", help="Edit an existing theme in place"
    )
    theme_edit_parser.add_argument("name")
    theme_edit_parser.add_argument("--description", default=None)
    theme_edit_parser.add_argument("--lore", default=None)
    edit_amount = theme_edit_parser.add_mutually_exclusive_group()
    edit_amount.add_argument("--count", type=int)
    edit_amount.add_argument("--percent", type=float)

    theme_remove_parser = rules_subs.add_parser(
        "theme-remove", help="Remove a theme by name"
    )
    theme_remove_parser.add_argument("name")

    rules_subs.add_parser("targets", help="Print the resolved target table")

    events_parser = subparsers.add_parser(
        "events",
        help="Author, validate and push the station-events family",
        epilog=(
            "Example: edcsc.py events validate --live "
            "(also: events rules, events content, events write, events push, "
            "events status). Exit codes: 0 success, 1 refused/findings, "
            "2 usage error."
        ),
    )
    events_parser.set_defaults(func=_events)
    events_subs = events_parser.add_subparsers(
        dest="events_command", metavar="<subcommand>"
    )

    events_rules_parser = events_subs.add_parser(
        "rules", help="Show and edit the station-events rules file"
    )
    events_rules_parser.set_defaults(func=_events_rules)
    events_rules_subs = events_rules_parser.add_subparsers(
        dest="events_rules_command", metavar="<subcommand>"
    )

    events_rules_subs.add_parser("show", help="Print the events rules JSON")

    events_set_parser = events_rules_subs.add_parser(
        "set", help="Set one scalar events rules key"
    )
    events_set_parser.add_argument("key")
    events_set_parser.add_argument("value")

    events_list_set_parser = events_rules_subs.add_parser(
        "list-set",
        help="Replace a list key with the given items (no items clears it)",
    )
    events_list_set_parser.add_argument("key")
    events_list_set_parser.add_argument("items", nargs="*")

    events_target_add_parser = events_rules_subs.add_parser(
        "target-add", help="Add a per-tag target override"
    )
    events_target_add_parser.add_argument("pattern")
    events_target_add_parser.add_argument("count")

    events_target_remove_parser = events_rules_subs.add_parser(
        "target-remove", help="Remove a target override by exact pattern"
    )
    events_target_remove_parser.add_argument("pattern")

    events_rules_subs.add_parser(
        "targets", help="Print the resolved per-tag target table"
    )

    events_theme_add_parser = events_rules_subs.add_parser(
        "theme-add", help="Add a shared theme (count or percent)"
    )
    events_theme_add_parser.add_argument("name")
    events_theme_add_parser.add_argument("--description", required=True)
    events_theme_add_parser.add_argument("--lore", default=None)
    events_add_amount = events_theme_add_parser.add_mutually_exclusive_group(
        required=True
    )
    events_add_amount.add_argument("--count", type=int)
    events_add_amount.add_argument("--percent", type=float)

    events_theme_edit_parser = events_rules_subs.add_parser(
        "theme-edit", help="Edit an existing shared theme in place"
    )
    events_theme_edit_parser.add_argument("name")
    events_theme_edit_parser.add_argument("--description", default=None)
    events_theme_edit_parser.add_argument("--lore", default=None)
    events_edit_amount = events_theme_edit_parser.add_mutually_exclusive_group()
    events_edit_amount.add_argument("--count", type=int)
    events_edit_amount.add_argument("--percent", type=float)

    events_theme_remove_parser = events_rules_subs.add_parser(
        "theme-remove", help="Remove a shared theme by name"
    )
    events_theme_remove_parser.add_argument("name")

    events_validate_parser = events_subs.add_parser(
        "validate",
        help="Validate the station-events family file (findings on stderr)",
        epilog=(
            "Example: edcsc.py events validate --live "
            "(validates this skill's attributed blocks in the live "
            "SpeechExtensions custom file). Exit codes: 0 clean, 1 findings, "
            "2 usage error."
        ),
    )
    events_validate_parser.add_argument(
        "--live",
        action="store_true",
        help=(
            "validate the live SpeechExtensions custom file instead of the "
            "generated station-events family file"
        ),
    )
    events_validate_parser.set_defaults(func=_events_validate)

    events_content_parser = events_subs.add_parser(
        "content",
        help="Print the generated station-events content as JSON",
        epilog=(
            "Example: edcsc.py events content "
            "(prints present, family_path, blocks and per-tag phrase counts)."
        ),
    )
    events_content_parser.set_defaults(func=_events_content)

    events_write_parser = events_subs.add_parser(
        "write",
        help="Write a station-events payload into the generated family file",
        epilog=(
            "Example: edcsc.py events write --payload payload.json "
            "(or pass - to read the payload from stdin). Exit codes: 0 "
            "success, 1 refused, 2 usage error."
        ),
    )
    events_write_parser.add_argument(
        "--payload",
        required=True,
        help="payload JSON file, or - to read the payload from stdin",
    )
    events_write_parser.set_defaults(func=_events_write)

    events_push_parser = events_subs.add_parser(
        "push",
        help=(
            "Re-validate the station-events family file and surgically deploy "
            "it to the live SpeechExtensions custom file"
        ),
        description=(
            "Re-validate the generated station-events family file and "
            "surgically reconcile its owned-tag blocks into the live "
            "EDCoPilot.SpeechExtensions.Custom.txt. Other lines in the live "
            "file are preserved verbatim. When the live file's folder is a "
            "git repository, the changed live file is committed there with "
            "a Co-authored-by trailer taken from --co-author; a dirty tree or "
            "missing --co-author refuses before writing. Otherwise non-empty "
            "previous live content is backed up under <state_dir>/backups/. "
            "An unchanged live file is a no-op."
        ),
        epilog=(
            'Example: edcsc.py events push --co-author "<harness> (<models>) '
            '<email>". Exit codes: 0 success, 1 refused, 2 usage error.'
        ),
    )
    events_push_parser.add_argument(
        "--co-author",
        default=None,
        metavar="VALUE",
        help=(
            "Co-authored-by trailer value for the runtime commit, formatted "
            "as '<harness> (<models>) <email>'; the script prefixes "
            "'Co-authored-by: '."
        ),
    )
    events_push_parser.set_defaults(func=_events_push)

    events_status_parser = events_subs.add_parser(
        "status",
        help=(
            "Print the station-events rules, generated and live state "
            "(always exits 0)"
        ),
        epilog=(
            "Example: edcsc.py events status "
            "(five prose lines: roots, events rules, events generated, "
            "events live)."
        ),
    )
    events_status_parser.set_defaults(func=_events_status)

    validate_parser = subparsers.add_parser(
        "validate",
        help="Validate a space-chatter file (findings on stderr)",
    )
    validate_parser.add_argument(
        "--live",
        action="store_true",
        help="validate the live custom file instead of the generated family file",
    )
    validate_parser.set_defaults(func=_validate)

    write_parser = subparsers.add_parser(
        "write",
        help="Write a payload into the generated family file and manifest",
    )
    write_parser.add_argument(
        "--payload",
        required=True,
        help="payload JSON file, or - to read the payload from stdin",
    )
    write_parser.set_defaults(func=_write)

    content_parser = subparsers.add_parser(
        "content",
        help="Print the generated content as JSON",
    )
    content_parser.set_defaults(func=_content)

    push_parser = subparsers.add_parser(
        "push",
        help=(
            "Validate the generated family file and deploy it to the live "
            "custom file (commits a git-backed runtime repository, otherwise "
            "backs up non-empty live content)"
        ),
        description=(
            "Validate the generated family file and copy its exact bytes to "
            "the live custom file. When the live file's folder is a git "
            "repository (the runtime deployed-output repository), the changed "
            "live file is committed there with subject 'feat: deploy space "
            "chatter custom file' and a Co-authored-by trailer taken from "
            "--co-author, and no timestamped backup is made; a dirty runtime "
            "tree or missing --co-author refuses before writing. Set "
            "EDCSC_AUTO_COMMIT=false to write the live file without "
            "committing. In a non-git folder, non-empty previous live content "
            "is backed up under <state_dir>/backups/ (missing or empty live "
            "content is not backed up). An unchanged live file is a no-op "
            "with no backup or commit."
        ),
        epilog=(
            'Example: edcsc.py push --co-author "<harness> (<models>) '
            '<email>" (the value is the trailer text after "Co-authored-by: "; '
            "the script prefixes it). Exit codes: 0 success, 1 refused, "
            "2 usage error."
        ),
    )
    push_parser.add_argument(
        "--co-author",
        default=None,
        metavar="VALUE",
        help=(
            "Co-authored-by trailer value for the runtime commit, formatted "
            "as '<harness> (<models>) <email>'; the script prefixes "
            "'Co-authored-by: '. Required when pushing to a git-backed "
            "runtime folder with auto-commit on."
        ),
    )
    push_parser.set_defaults(func=_push)

    status_parser = subparsers.add_parser(
        "status",
        help="Print the current rules, generated and live state (always exits 0)",
    )
    status_parser.set_defaults(func=_status)

    version_parser = subparsers.add_parser(
        "version", help="Print the release version"
    )
    version_parser.set_defaults(func=command_version)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command is None:
        parser.print_help()
        return 0

    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
