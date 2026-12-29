"""CLI entry point for the EDCoPilot fleet-carrier-chatter skill.

Every subcommand is a thin, scriptable wrapper around one function in the
``edcfc`` package. Exit codes: 0 success, 1 refused/findings, 2 usage error;
a usage error's message goes to stderr, so stdout stays parseable. argparse
owns the parse-error exit (2, message on stderr); the ``version`` subcommand
prints the release version, and ``rules`` shows and edits the persistent rules
state file. ``doctor`` checks the environment, roots and state files with
``OK``/``FAIL``/``WARN`` lines, ``status`` prints a prose state summary and
always exits 0, ``validate`` checks the generated family file (or the live
custom file with ``--live``), ``content`` prints the generated content as
JSON, ``write`` validates a payload against the rules and writes the generated
family file plus the shared ``generated/README.md``, and ``push`` validates the
generated family file and surgically deploys its owned-tag blocks to the live
custom file (git-backed runtime commit or non-git timestamped backup).
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import re
import sys
from pathlib import Path

from edcfc import __version__
from edcfc.common import config
from edcfc.common.attribution import ATTRIBUTION_SKILL, render_attribution
from edcfc.scan.journal import scan_carrier_services
from edcfc.state.rules import (
    LIST_KEYS,
    OWN_FC_MODES,
    SCALAR_KEYS,
    Plot,
    RulesError,
    TargetOverride,
    Theme,
    effective_target,
    format_rules_json,
    load_rules,
    matched_override,
    resolve_plot_balance,
    resolve_targets,
    resolve_theme_balance,
    rules_problems,
    save_rules,
)
from edcfc.state.tags import OWNED_TAGS
from edcfc.validate.checks import (
    Finding,
    master_event_observations,
    parse_events_file,
    validate_events_content,
)
from edcfc.write.runtime_git import PushError, is_git_repo
from edcfc.write.writer import (
    EventsContentError,
    EventsPayloadError,
    _family_renderings,
    push_events_family,
    read_events_content,
    refresh_generated_readme,
    write_events_content,
)


def command_version(args: argparse.Namespace) -> int:
    """Print the release version and nothing else."""
    print(__version__)
    return 0


# ---------------------------------------------------------------------------
# Shared output helpers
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


# ---------------------------------------------------------------------------
# doctor
# ---------------------------------------------------------------------------


def _doctor(args: argparse.Namespace) -> int:
    """Environment and path checks: exit 1 on any FAIL, 0 otherwise.

    ``OK``/``FAIL`` lines carry the path detail; failures add an indented
    ``fix:`` hint. Optional state files (master, rules, generated, live) that
    simply do not exist yet are bare ``WARN`` lines and never move the exit
    code; corrupt rules state is a FAIL. After the custom files folder check
    (when the folder exists) a ``runtime repo`` line reports whether that
    folder is a git repository (``OK`` with auto-commit on/off) or not
    (``WARN``: push keeps timestamped backups under ``<state_dir>/backups``);
    the WARN never moves the exit code.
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
            "set EDCFC_CONTENT_ROOT (or EDCG_CONTENT_DEFINITIONS_ROOT) to an "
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
            "set EDCFC_EDCOPILOT_ROOT (or EDCG_EDCOPILOT_ROOT) to EDCoPilot's "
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
            "check that EDCFC_EDCOPILOT_ROOT points at EDCoPilot",
        )

    master = config.speech_extensions_master_file_path(env)
    if master.is_file():
        passed &= _report_line(
            "speech extensions master", True, str(master)
        )
    else:
        _warn_line(
            "speech extensions master",
            f"not found - {master} (token validation limited to the shipped "
            "baseline)",
        )

    rules_path = config.rules_file_path(env)
    if not rules_path.is_file():
        _warn_line("rules", f"not found - {rules_path}")
    else:
        try:
            load_rules(rules_path)
        except RulesError as exc:
            passed &= _report_line(
                "rules",
                False,
                str(exc),
                "repair or remove the corrupt rules file, then configure the "
                "rules again with the edcfc rules commands",
            )
        else:
            passed &= _report_line("rules", True, str(rules_path))

    family = config.family_file_path(env)
    if family.is_file():
        passed &= _report_line("generated", True, str(family))
    else:
        _warn_line("generated", f"not found - {family}")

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

# A bare integer literal (optional leading minus; range checks decide whether
# a negative value is a refusal rather than a usage error).
_INT_RE = re.compile(r"-?\d+\Z")


def _rules_usage(message: str) -> int:
    """Report a rules usage error: message on stderr, exit 2, empty stdout."""
    print(f"edcfc rules: {message}", file=sys.stderr)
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
            "check that the content root and its context/fleet-carrier-events "
            "folder exist and are writable, then run the command again",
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
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


def _read_payload(source: str) -> str | None:
    """The payload text from ``source``: a file path, or ``-`` for stdin.

    Returns None after printing an ``error:``/``fix:`` refusal when the
    source cannot be read or decoded, so the caller exits 1 without a
    traceback.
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


def _set_scalar(rules, path, key: str, raw: str) -> int:
    """Apply one ``rules set <key> <value>`` edit, validating the value.

    Type failures are usage errors (exit 2); range refusals are diagnosed
    refusals (exit 1) and leave the state file untouched. On success the new
    value is printed as ``edcfc: <key> = <json value>``.
    """
    if key in ("replace_shipped", "canon_as_reality", "visitor_plots"):
        parsed_bool = _parse_bool(raw)
        if parsed_bool is None:
            return _rules_usage(f"{key} expects true or false, got {raw!r}")
        setattr(rules, key, parsed_bool)
    elif key in ("own_fc_ads", "own_fc_chatter"):
        mode = raw.strip().lower()
        if mode not in OWN_FC_MODES:
            return _diagnose(
                f"{key} must be \"exclusive\" or \"additional\", got {raw!r}",
                f"pass exclusive or additional (e.g. edcfc rules set {key} "
                "additional)",
            )
        setattr(rules, key, mode)
    elif key == "target_total":
        parsed_int = _parse_int(raw)
        if parsed_int is None:
            return _rules_usage(
                f"target_total expects an integer, got {raw!r}"
            )
        if parsed_int < 0:
            return _diagnose(
                f"target_total must be a non-negative integer, got "
                f"{parsed_int}",
                "pass 0 or a positive integer (e.g. edcfc rules set "
                "target_total 10)",
            )
        rules.target_total = parsed_int
    else:  # language
        cleaned = raw.strip()
        if not cleaned:
            return _diagnose(
                "language must be a non-empty string",
                'pass a language name (e.g. edcfc rules set language "English")',
            )
        rules.language = cleaned

    status = _save_rules_or_refuse(rules, path)
    if status != 0:
        return status
    shown = json.dumps(getattr(rules, key), ensure_ascii=False)
    print(f"edcfc: {key} = {shown}")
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
                f"pass one or more non-empty items (e.g. edcfc rules list-set "
                f"{key} dry clipped) or none to clear the list",
            )
        cleaned.append(item.strip())
    setattr(rules, key, cleaned)

    status = _save_rules_or_refuse(rules, path)
    if status != 0:
        return status
    print(f"edcfc: {key} = {json.dumps(cleaned, ensure_ascii=False)}")
    return 0


def _target_add(rules, path, pattern_arg: str, count_arg: str) -> int:
    """Append one target override; blank patterns and negative counts refuse."""
    pattern = pattern_arg.strip()
    if not pattern:
        return _diagnose(
            "target override pattern must not be empty",
            "pass a non-empty glob pattern (e.g. edcfc rules "
            "target-add 'FleetCarrierOwner*' 12)",
        )
    count = _parse_int(count_arg)
    if count is None:
        return _rules_usage(
            f"target override count expects an integer, got {count_arg!r}"
        )
    if count < 0:
        return _diagnose(
            f"target override count must be a non-negative integer, got "
            f"{count}",
            "pass 0 or greater (e.g. edcfc rules target-add "
            "'FleetCarrierOwner*' 12)",
        )

    rules.target_overrides.append(
        TargetOverride(pattern=pattern, count=count)
    )
    status = _save_rules_or_refuse(rules, path)
    if status != 0:
        return status
    print(f"edcfc: target override: {pattern} = {count}")
    return 0


def _target_remove(rules, path, pattern_arg: str) -> int:
    """Remove the first override whose pattern matches exactly."""
    pattern = pattern_arg.strip()
    for index, override in enumerate(rules.target_overrides):
        if override.pattern == pattern:
            del rules.target_overrides[index]
            status = _save_rules_or_refuse(rules, path)
            if status != 0:
                return status
            print(f"edcfc: removed target override: {override.pattern}")
            return 0
    return _diagnose(
        f"no such target override: {pattern_arg}",
        "list overrides with: edcfc rules show",
    )


def _targets(rules) -> int:
    """Print the resolved target table, theme balance and plot balance.

    Any tag-target problem or theme/plot balance problem prints as
    ``error:``/``fix:`` pairs and returns 1 with nothing on stdout.
    """
    targets, problems = resolve_targets(rules, OWNED_TAGS)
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

    theme_quotas, theme_problems = resolve_theme_balance(rules, phrase_total)
    plot_quotas, plot_problems = resolve_plot_balance(
        rules, OWNED_TAGS, targets, phrase_total
    )
    balance_problems = list(theme_problems) + list(plot_problems)
    if balance_problems:
        for error, fix in balance_problems:
            _diagnose(error, fix)
        return 1

    for tag in OWNED_TAGS:
        target = targets[tag]
        pattern = matched_override(rules, tag)
        suffix = f"override: {pattern}" if pattern is not None else "default"
        print(f"edcfc: {tag}: {target} ({suffix})")
    print(f"edcfc: {tag_count} tag(s), {phrase_total} phrase(s)")
    for theme in rules.themes:
        quota = theme_quotas[theme.name]
        if theme.count is not None:
            amount = f"count {theme.count}"
        else:
            amount = f"percent {_format_percent(theme.percent)}"
        print(f"edcfc: theme {theme.name}: {quota} phrase(s) ({amount})")
    print(f"edcfc: themed phrases: {sum(theme_quotas.values())}/{phrase_total}")
    if rules.plots:
        for plot in rules.plots:
            quota = plot_quotas[plot.name]
            if plot.count is not None:
                amount = f"count {plot.count}"
            else:
                amount = f"percent {_format_percent(plot.percent)}"
            line = f"edcfc: plot {plot.name}: {quota} phrase(s) ({amount})"
            if plot.tags:
                line += f"; tags: {', '.join(plot.tags)}"
            print(line)
        print(
            f"edcfc: plotted phrases: {sum(plot_quotas.values())}/{phrase_total}"
        )
    return 0


def _theme_add(rules, path, args: argparse.Namespace) -> int:
    """Add one theme; duplicate names and bad ranges are refusals (exit 1)."""
    name = args.name.strip()
    if not name:
        return _diagnose(
            "theme name must not be empty",
            'pass a non-empty name (e.g. edcfc rules theme-add traffic '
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
                "edit it with: edcfc rules theme-edit <name> ..., or remove "
                "it first with: edcfc rules theme-remove <name>",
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
    print(f"edcfc: added theme: {name}")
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
            "list themes with: edcfc rules show",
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
    print(f"edcfc: updated theme: {theme.name}")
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
            print(f"edcfc: removed theme: {theme.name}")
            return 0
    return _diagnose(
        f"no such theme: {name_arg}",
        "list themes with: edcfc rules show",
    )


def _plot_add(rules, path, args: argparse.Namespace) -> int:
    """Add one plot; duplicate names, blank tags and bad amounts refuse."""
    name = args.name.strip()
    if not name:
        return _diagnose(
            "plot name must not be empty",
            "pass a non-empty name for the human's plot "
            "(edcfc rules plot-add <name> --description <text> --count 2)",
        )
    description = args.description.strip()
    if not description:
        return _diagnose(
            "plot description must not be empty",
            "pass a non-empty --description text",
        )
    lowered = name.lower()
    for existing in rules.plots:
        if existing.name.strip().lower() == lowered:
            return _diagnose(
                f"plot {name!r} already exists",
                "edit it with: edcfc rules plot-edit <name> ..., or remove "
                "it first with: edcfc rules plot-remove <name>",
            )

    tags: list[str] = []
    for pattern_arg in args.tag or []:
        if not pattern_arg.strip():
            return _diagnose(
                "plot tag pattern must not be empty",
                "pass a non-empty glob pattern with --tag <pattern>",
            )
        tags.append(pattern_arg.strip())

    lore = (args.lore or "").strip()
    if args.count is not None:
        if args.count < 0:
            return _diagnose(
                f"plot count must be a non-negative integer, got {args.count}",
                "pass 0 or greater with --count <n>",
            )
        plot = Plot(
            name=name,
            description=description,
            lore=lore,
            count=args.count,
            percent=None,
            tags=tags,
        )
    else:
        percent = _normalize_percent(args.percent)
        if not (0 < percent <= 100):
            return _diagnose(
                f"plot percent must be greater than 0 and at most 100, got "
                f"{_format_percent(percent)}",
                "pass --percent with a value from 0 (exclusive) to 100",
            )
        plot = Plot(
            name=name,
            description=description,
            lore=lore,
            count=None,
            percent=percent,
            tags=tags,
        )

    rules.plots.append(plot)
    status = _save_rules_or_refuse(rules, path)
    if status != 0:
        return status
    print(f"edcfc: added plot: {name}")
    return 0


def _plot_edit(rules, path, args: argparse.Namespace) -> int:
    """Edit an existing plot in place, preserving declaration order.

    ``--count`` sets count and clears percent; ``--percent`` sets percent and
    clears count. ``--tag`` replaces the tag scope and ``--all-tags`` clears
    it (supplying both is a usage error, checked before load).
    """
    needle = args.name.strip().lower()
    index = next(
        (
            position
            for position, plot in enumerate(rules.plots)
            if plot.name.strip().lower() == needle
        ),
        None,
    )
    if index is None:
        return _diagnose(
            f"no such plot: {args.name}",
            "list plots with: edcfc rules show",
        )

    description = None
    if args.description is not None:
        description = args.description.strip()
        if not description:
            return _diagnose(
                "plot description must not be empty",
                "pass a non-empty --description text",
            )
    if args.count is not None and args.count < 0:
        return _diagnose(
            f"plot count must be a non-negative integer, got {args.count}",
            "pass 0 or greater with --count <n>",
        )
    percent = None
    if args.percent is not None:
        percent = _normalize_percent(args.percent)
        if not (0 < percent <= 100):
            return _diagnose(
                f"plot percent must be greater than 0 and at most 100, got "
                f"{_format_percent(percent)}",
                "pass --percent with a value from 0 (exclusive) to 100",
            )
    tags = None
    if args.tag is not None:
        tags = []
        for pattern_arg in args.tag:
            if not pattern_arg.strip():
                return _diagnose(
                    "plot tag pattern must not be empty",
                    "pass a non-empty glob pattern with --tag <pattern>",
                )
            tags.append(pattern_arg.strip())

    plot = rules.plots[index]
    if description is not None:
        plot.description = description
    if args.lore is not None:
        plot.lore = args.lore.strip()
    if args.count is not None:
        plot.count = args.count
        plot.percent = None
    elif args.percent is not None:
        plot.percent = percent
        plot.count = None
    if tags is not None:
        plot.tags = tags
    elif args.all_tags:
        plot.tags = []

    status = _save_rules_or_refuse(rules, path)
    if status != 0:
        return status
    print(f"edcfc: updated plot: {plot.name}")
    return 0


def _plot_remove(rules, path, name_arg: str) -> int:
    """Remove one plot by case-insensitive name; unknown is a refusal."""
    needle = name_arg.strip().lower()
    for index, plot in enumerate(rules.plots):
        if plot.name.strip().lower() == needle:
            del rules.plots[index]
            status = _save_rules_or_refuse(rules, path)
            if status != 0:
                return status
            print(f"edcfc: removed plot: {plot.name}")
            return 0
    return _diagnose(
        f"no such plot: {name_arg}",
        "list plots with: edcfc rules show",
    )


def _rules(args: argparse.Namespace) -> int:
    """The rules handler: read-modify-write the rules file behind the CLI.

    The rules file path comes from :func:`config.rules_file_path` (the content
    root's ``context/fleet-carrier-events/`` folder), so tests pin
    ``EDCFC_CONTENT_ROOT`` to keep the state hermetic. Pure usage errors are
    rejected before the file is read; a corrupt file is a refusal:
    :class:`RulesError` becomes a stderr diagnosis and exit 1, never a
    traceback.
    """
    command = args.rules_command
    if command is None:
        return _rules_usage(
            "a subcommand is required (show, set, list-set, target-add, "
            "target-remove, targets, theme-add, theme-edit, theme-remove, "
            "plot-add, plot-edit, plot-remove)"
        )
    if command == "set" and args.key not in SCALAR_KEYS:
        return _rules_usage(
            f"unknown scalar key {args.key!r} (expected one of "
            f"{', '.join(SCALAR_KEYS)})"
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
    if command == "plot-edit":
        if args.all_tags and args.tag:
            return _rules_usage(
                "plot-edit accepts either --tag or --all-tags, not both"
            )
        if (
            args.description is None
            and args.lore is None
            and args.count is None
            and args.percent is None
            and not args.tag
            and not args.all_tags
        ):
            return _rules_usage(
                "plot-edit requires at least one of --description, --lore, "
                "--count, --percent, --tag or --all-tags"
            )

    path = config.rules_file_path(os.environ)
    try:
        rules = load_rules(path)
    except RulesError as exc:
        print(f"edcfc: {exc}", file=sys.stderr)
        return 1

    if command == "show":
        print(format_rules_json(rules), end="")
        return 0
    if command == "set":
        return _set_scalar(rules, path, args.key, args.value)
    if command == "list-set":
        return _list_set(rules, path, args.key, args.items)
    if command == "target-add":
        return _target_add(rules, path, args.pattern, args.count)
    if command == "target-remove":
        return _target_remove(rules, path, args.pattern)
    if command == "targets":
        return _targets(rules)
    if command == "theme-add":
        return _theme_add(rules, path, args)
    if command == "theme-edit":
        return _theme_edit(rules, path, args)
    if command == "theme-remove":
        return _theme_remove(rules, path, args.name)
    if command == "plot-add":
        return _plot_add(rules, path, args)
    if command == "plot-edit":
        return _plot_edit(rules, path, args)
    if command == "plot-remove":
        return _plot_remove(rules, path, args.name)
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
# carrier-services
# ---------------------------------------------------------------------------


def _carrier_services(args: argparse.Namespace) -> int:
    """Detect and print the FleetCarrier service state from the journals.

    Read-only: journals are never written and the rules file is untouched.
    Exit 0 both when a FleetCarrier was found (four ``edcfc:`` lines) and when
    no journals or FleetCarrier stats were found (one ``edcfc:`` line).
    """
    env = dict(os.environ)
    journal_dir = config.journal_dir(env)
    result = scan_carrier_services(journal_dir)
    if not result.found:
        print(
            "edcfc: no fleet carrier services found in journals: "
            f"{journal_dir}"
        )
        return 0

    carrier_type = result.carrier_type or "FleetCarrier"
    print(
        f"edcfc: carrier: {result.name} ({result.callsign}, "
        f"{carrier_type} {result.carrier_id})"
    )
    installed_parts: list[str] = []
    for service in result.services:
        if not service.installed:
            continue
        if service.crew_name:
            installed_parts.append(
                f"{service.role} ({service.token}, {service.crew_name})"
            )
        else:
            installed_parts.append(f"{service.role} ({service.token})")
    print(f"edcfc: installed services: {', '.join(installed_parts)}")
    not_installed = [
        service.role for service in result.services if not service.installed
    ]
    not_installed_text = ", ".join(not_installed) if not_installed else "none"
    print(f"edcfc: not installed: {not_installed_text}")
    print(
        f"edcfc: installed tokens: {', '.join(result.installed_tokens)}"
    )
    return 0


# ---------------------------------------------------------------------------
# validate
# ---------------------------------------------------------------------------


def _validate(args: argparse.Namespace) -> int:
    """The validate handler: check a fleet-carrier-events file.

    The target is the generated family file by default — the file this skill
    authors — or the live SpeechExtensions custom file with ``--live``, the
    file EDCoPilot actually loads. Exit 1 when any error-level finding exists,
    0 when clean (warnings alone do not fail). A missing target file validates
    as empty text; bytes that are not valid UTF-8 are an error-level
    ``encoding`` finding; a corrupt rules file prints any accumulated findings
    and then the ``edcfc:`` diagnosis, exit 1.
    """
    env = dict(os.environ)
    findings: list[Finding] = []

    live = bool(getattr(args, "live", False))
    target = (
        config.speech_extensions_custom_file_path(env)
        if live
        else config.family_file_path(env)
    )
    text: str | None = None
    try:
        text = target.read_text(encoding="utf-8-sig")
    except FileNotFoundError:
        text = ""  # a missing file validates as empty text
    except OSError as exc:
        return _diagnose(
            f"cannot read the fleet-carrier events file {target}: {exc}",
            "check that the fleet-carrier events file path exists and is "
            "readable, then run validate again",
        )
    except UnicodeDecodeError as exc:
        findings.append(
            Finding(
                "error",
                "encoding",
                f"{target} is not valid UTF-8: {exc}",
            )
        )

    try:
        rules = load_rules(config.rules_file_path(env))
    except RulesError as exc:
        # Nothing may be silently dropped: the accumulated findings (e.g. an
        # encoding error) print before the refusal diagnosis.
        for finding in findings:
            print(f"{finding.level}: {finding.message}", file=sys.stderr)
        print(f"edcfc: {exc}", file=sys.stderr)
        return 1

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


# ---------------------------------------------------------------------------
# content
# ---------------------------------------------------------------------------


def _content(args: argparse.Namespace) -> int:
    """The content handler: print the generated family content JSON.

    A missing family file is a valid empty result (exit 0, ``present: false``);
    parse findings print as ``error:`` lines on stderr and exit 1 with empty
    stdout; an unreadable or undecodable file is diagnosed without a
    traceback.
    """
    env = dict(os.environ)
    try:
        result = read_events_content(config.family_file_path(env))
    except EventsContentError as exc:
        for finding in exc.findings:
            print(f"{finding.level}: {finding.message}", file=sys.stderr)
        return 1
    except (OSError, UnicodeDecodeError) as exc:
        return _diagnose(
            f"cannot read the generated fleet-carrier family file: {exc}",
            "check the generated fleet-carrier family file path and its "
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


# ---------------------------------------------------------------------------
# write
# ---------------------------------------------------------------------------


def _write(args: argparse.Namespace) -> int:
    """The write handler: validate the payload and write the family file.

    Exit 0 on success; 1 on refusal — an unreadable or non-JSON payload, a
    corrupt rules file, an invalid payload or rendered content (aggregated
    ``error:``/``fix:`` lines on stderr), or an unwritable target, never a
    traceback; 2 on usage error (argparse owns the required ``--payload``
    flag). Nothing is written on any refusal. After the family file is
    written, ``generated/README.md`` is refreshed byte-identically.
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
        return _diagnose(
            f"{exc}",
            "repair or remove the rules file, then configure the rules again "
            "with the edcfc rules commands",
        )

    master_tokens, master_voices, master_present = master_event_observations(
        config.speech_extensions_master_file_path(env)
    )
    try:
        result = write_events_content(
            payload,
            family_path=config.family_file_path(env),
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
            f"cannot write the generated fleet-carrier family file: {exc}",
            "check the content root and its generated/ and "
            "context/fleet-carrier-events folders, then write again",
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
        f"edcfc: wrote {result.blocks_written} tag block(s), "
        f"{phrase_count} phrase(s); file: {result.file_path}"
    )
    return 0


# ---------------------------------------------------------------------------
# push
# ---------------------------------------------------------------------------


def _push(args: argparse.Namespace) -> int:
    """The push handler: re-validate the family file and deploy it.

    Refuses (exit 1, ``error:``/``fix:`` on stderr) when the generated
    fleet-carrier family file is missing, unreadable or not UTF-8, the rules
    file is corrupt, or :func:`validate_events_content` reports any
    error-level finding (findings print first, then the refusal diagnosis).
    Those refusals happen before :func:`push_events_family`, so the live file
    and any runtime repository stay untouched. On success one summary line
    prints to stdout: unchanged, runtime commit, auto-commit disabled, backup,
    or no previous live content.
    """
    env = dict(os.environ)
    family = config.family_file_path(env)
    live = config.speech_extensions_custom_file_path(env)

    if not family.is_file():
        return _diagnose(
            f"generated fleet-carrier family file not found: {family}",
            "run edcfc write --payload <file> first to generate the "
            "fleet-carrier family file, then push",
        )
    try:
        raw = family.read_bytes()
    except OSError as exc:
        return _diagnose(
            f"cannot read the generated fleet-carrier family file {family}: "
            f"{exc}",
            "check the generated fleet-carrier family file path and its "
            "permissions, then push again",
        )
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        return _diagnose(
            f"the generated fleet-carrier family file {family} is not valid "
            f"UTF-8: {exc}",
            "regenerate the fleet-carrier family file with edcfc write so it "
            "is UTF-8, then push",
        )

    try:
        rules = load_rules(config.rules_file_path(env))
    except RulesError as exc:
        return _diagnose(
            f"{exc}",
            "repair or remove the rules file, then configure the rules again "
            "with the edcfc rules commands",
        )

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
            "refusing to push: the generated fleet-carrier family file does "
            "not validate",
            "fix the findings above (edit the payload and rerun edcfc write, "
            "or adjust the rules), then validate and push again",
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
            f"cannot push the generated fleet-carrier family file to {live}: "
            f"{exc}",
            "check that the EDCoPilot root and its User custom files folder "
            "exist and are writable, close EDCoPilot, then push again",
        )

    if result.unchanged:
        print(
            f"edcfc: live fleet-carrier blocks already up to date "
            f"({result.blocks_written} block(s)); no backup or commit"
        )
    elif result.runtime_repo:
        if result.commit_hash is not None:
            print(
                f"edcfc: pushed {result.blocks_written} tag block(s); runtime "
                f"commit: {result.commit_hash}"
            )
        else:
            print(
                f"edcfc: pushed {result.blocks_written} tag block(s); "
                "auto-commit disabled: commit the live file in the runtime "
                "repository"
            )
    elif result.backup_path is not None:
        print(
            f"edcfc: pushed {result.blocks_written} tag block(s); backup: "
            f"{result.backup_path}"
        )
    else:
        print(
            f"edcfc: pushed {result.blocks_written} tag block(s); no previous "
            "live content to back up"
        )
    return 0


# ---------------------------------------------------------------------------
# status
# ---------------------------------------------------------------------------


def _status_rules_line(env) -> str:
    """One prose line describing the rules state at the rules file path."""
    rules_path = config.rules_file_path(env)
    try:
        rules = load_rules(rules_path)
    except RulesError as exc:
        return f"rules: invalid ({rules_path}): {exc}"
    if not rules_path.is_file():
        return f"rules: not configured ({rules_path})"
    problems = rules_problems(rules, OWNED_TAGS)
    if problems:
        return f"rules: invalid ({rules_path}): {problems[0][0]}"
    targeted = sum(
        1
        for tag in OWNED_TAGS
        if (effective_target(rules, tag) or 0) > 0
    )
    overrides = len(rules.target_overrides)
    mode = "replace" if rules.replace_shipped else "supplement"
    return (
        f"rules: configured ({targeted} tag(s) targeted, "
        f"{overrides} override(s), {len(rules.themes)} theme(s), "
        f"{len(rules.plots)} plot(s), {mode})"
    )


def _status_generated_line(env) -> str:
    """One prose line describing the generated fleet-carrier family file."""
    family_path = config.family_file_path(env)
    try:
        result = read_events_content(family_path)
    except EventsContentError as exc:
        first = exc.findings[0].message if exc.findings else "unparseable"
        return f"generated: invalid ({family_path}): {first}"
    except (OSError, UnicodeDecodeError) as exc:
        return f"generated: invalid ({family_path}): {exc}"
    if not result.present:
        return f"generated: missing ({family_path})"
    phrases = sum(result.tags.values())
    return (
        f"generated: {len(result.blocks)} tag(s), "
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


def _status_live_line(env) -> str:
    """One prose line comparing the live SpeechExtensions file with the family."""
    live_path = config.speech_extensions_custom_file_path(env)
    family_path = config.family_file_path(env)
    try:
        live_bytes = live_path.read_bytes()
    except OSError:
        return f"live: missing ({live_path})"
    try:
        live_text = live_bytes.decode("utf-8-sig")
    except UnicodeDecodeError:
        return "live: differs from generated"
    try:
        family_bytes = family_path.read_bytes()
    except OSError:
        return "live: differs from generated"
    try:
        family_text = family_bytes.decode("utf-8-sig")
    except UnicodeDecodeError:
        return "live: differs from generated"
    try:
        if parse_events_file(family_text).findings:
            return "live: differs from generated"
        family_map = _family_renderings(family_text)
        live_map, conflict = _live_attributed_renderings(live_text)
    except Exception:
        return "live: differs from generated"
    if conflict or family_map != live_map:
        return "live: differs from generated"
    return f"live: in sync with generated ({len(family_map)} block(s))"


def _status(args: argparse.Namespace) -> int:
    """The status handler: five prose lines, always exit 0.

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
    print(_status_rules_line(env))
    print(_status_generated_line(env))
    print(_status_live_line(env))
    return 0


# ---------------------------------------------------------------------------
# Parser
# ---------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="edcfc",
        description=(
            "EDCoPilot fleet-carrier-chatter commands\n\n"
            "Example: edcfc.py validate --live (also: edcfc.py write "
            "--payload <file>, edcfc.py push, edcfc.py status, "
            "edcfc.py doctor, edcfc.py carrier-services)."
        ),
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
        epilog=(
            "Example: edcfc.py doctor (checks Python, both roots, the custom "
            "files folder, runtime repo, master, rules, generated and live "
            "state). Exit codes: 0 no FAIL, 1 any FAIL."
        ),
    )
    doctor_parser.set_defaults(func=_doctor)

    rules_parser = subparsers.add_parser(
        "rules",
        help="Show and edit the fleet-carrier-chatter rules file",
        epilog=(
            "Example: edcfc.py rules show (also: rules set, rules list-set, "
            "rules target-add, rules target-remove, rules targets, rules "
            "theme-add, rules theme-edit, rules theme-remove, rules plot-add, "
            "rules plot-edit, rules plot-remove). Exit codes: 0 success, "
            "1 refused, 2 usage error."
        ),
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

    target_add_parser = rules_subs.add_parser(
        "target-add", help="Add a per-tag target override"
    )
    target_add_parser.add_argument("pattern")
    target_add_parser.add_argument("count")

    target_remove_parser = rules_subs.add_parser(
        "target-remove", help="Remove a target override by exact pattern"
    )
    target_remove_parser.add_argument("pattern")

    rules_subs.add_parser(
        "targets", help="Print the resolved per-tag target table"
    )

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

    plot_add_parser = rules_subs.add_parser(
        "plot-add", help="Add a running plot (count or percent, optional tags)"
    )
    plot_add_parser.add_argument("name")
    plot_add_parser.add_argument("--description", required=True)
    plot_add_parser.add_argument("--lore", default=None)
    plot_add_parser.add_argument(
        "--tag",
        action="append",
        default=None,
        metavar="PATTERN",
        help="Tag glob the plot applies to; repeat for several patterns",
    )
    plot_add_amount = plot_add_parser.add_mutually_exclusive_group(
        required=True
    )
    plot_add_amount.add_argument("--count", type=int)
    plot_add_amount.add_argument("--percent", type=float)

    plot_edit_parser = rules_subs.add_parser(
        "plot-edit", help="Edit an existing plot in place"
    )
    plot_edit_parser.add_argument("name")
    plot_edit_parser.add_argument("--description", default=None)
    plot_edit_parser.add_argument("--lore", default=None)
    plot_edit_parser.add_argument(
        "--tag",
        action="append",
        default=None,
        metavar="PATTERN",
        help="Replace the plot's tag scope with these glob patterns",
    )
    plot_edit_parser.add_argument(
        "--all-tags",
        action="store_true",
        help="Clear the plot's tag scope (apply to all owned tags)",
    )
    plot_edit_amount = plot_edit_parser.add_mutually_exclusive_group()
    plot_edit_amount.add_argument("--count", type=int)
    plot_edit_amount.add_argument("--percent", type=float)

    plot_remove_parser = rules_subs.add_parser(
        "plot-remove", help="Remove a plot by name"
    )
    plot_remove_parser.add_argument("name")

    carrier_services_parser = subparsers.add_parser(
        "carrier-services",
        help=(
            "Read Elite Dangerous journals and print the FleetCarrier "
            "service state (always exits 0)"
        ),
        epilog=(
            "Example: edcfc.py carrier-services (reads the journal folder "
            "from EDCFC_JOURNAL_DIR, EDCPH_JOURNAL_DIR, EDCG_JOURNAL_DIR or "
            "the default Elite Dangerous Saved Games folder; read-only, "
            "never writes rules or journals)."
        ),
    )
    carrier_services_parser.set_defaults(func=_carrier_services)

    validate_parser = subparsers.add_parser(
        "validate",
        help="Validate the fleet-carrier family file (findings on stderr)",
        epilog=(
            "Example: edcfc.py validate --live (validates this skill's "
            "attributed blocks in the live SpeechExtensions custom file). "
            "Exit codes: 0 clean, 1 findings, 2 usage error."
        ),
    )
    validate_parser.add_argument(
        "--live",
        action="store_true",
        help=(
            "validate the live SpeechExtensions custom file instead of the "
            "generated fleet-carrier family file"
        ),
    )
    validate_parser.set_defaults(func=_validate)

    content_parser = subparsers.add_parser(
        "content",
        help="Print the generated fleet-carrier content as JSON",
        epilog=(
            "Example: edcfc.py content (prints present, family_path, blocks "
            "and per-tag phrase counts)."
        ),
    )
    content_parser.set_defaults(func=_content)

    write_parser = subparsers.add_parser(
        "write",
        help="Write a fleet-carrier payload into the generated family file",
        epilog=(
            "Example: edcfc.py write --payload <file> (or pass - to read the "
            "payload from stdin). Exit codes: 0 success, 1 refused, 2 usage "
            "error."
        ),
    )
    write_parser.add_argument(
        "--payload",
        required=True,
        help="payload JSON file, or - to read the payload from stdin",
    )
    write_parser.set_defaults(func=_write)

    push_parser = subparsers.add_parser(
        "push",
        help=(
            "Re-validate the fleet-carrier family file and surgically deploy "
            "it to the live SpeechExtensions custom file"
        ),
        description=(
            "Re-validate the generated fleet-carrier family file and "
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
            'Example: edcfc.py push --co-author "<harness> (<models>) '
            '<email>". Exit codes: 0 success, 1 refused, 2 usage error.'
        ),
    )
    push_parser.add_argument(
        "--co-author",
        default=None,
        metavar="VALUE",
        help=(
            "Co-authored-by trailer value for the runtime commit, formatted "
            "as '<harness> (<models>) <email>'; the script prefixes "
            "'Co-authored-by: '."
        ),
    )
    push_parser.set_defaults(func=_push)

    status_parser = subparsers.add_parser(
        "status",
        help=(
            "Print the fleet-carrier rules, generated and live state "
            "(always exits 0)"
        ),
        epilog=(
            "Example: edcfc.py status (five prose lines: roots, rules, "
            "generated, live)."
        ),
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
