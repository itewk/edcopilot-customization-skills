"""CLI entry point for the EDCoPilot copilot-events skill.

Every subcommand is a thin, scriptable wrapper around one function in the
``edcpe`` package. Exit codes: 0 success, 1 refused/findings, 2 usage error;
a usage error's message goes to stderr, so stdout stays parseable. argparse
owns the parse-error exit (2, message on stderr); the ``version`` subcommand
prints the release version, ``profile`` lists, creates and selects personality
profiles, ``rules`` shows and edits the selected profile's persistent rules
file, ``doctor`` checks the environment with ``OK``/``FAIL``/``WARN`` lines,
``status`` prints a prose state summary and always exits 0, ``validate`` checks
the selected profile's generated family file (or the live custom file with
``--live``), ``content`` prints the generated content as JSON,
``filter-report`` simulates the Ship AI Personality setting dimensions over the
family file, ``write`` validates a payload against the profile rules and
writes the generated family file, and ``push`` validates the generated family
file and surgically deploys its owned-tag blocks to the live custom file.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import re
import sys
from pathlib import Path
from typing import Mapping

from edcpe import __version__
from edcpe.common import config
from edcpe.common.attribution import ATTRIBUTION_SKILL, render_attribution
from edcpe.state.profiles import (
    ProfileError,
    label_for,
    list_profiles,
    new_profile,
    read_active_profile,
    resolve_profile,
    use_profile,
)
from edcpe.state.rules import (
    LIST_KEYS,
    SCALAR_KEYS,
    FilterQuota,
    Rules,
    RulesError,
    TargetOverride,
    Theme,
    default_target_cap,
    default_target_cap_applies,
    effective_target,
    format_rules_json,
    load_rules,
    matched_override,
    resolve_filter_balance,
    resolve_targets,
    resolve_theme_balance,
    rules_problems,
    save_rules,
    variation_warnings,
)
from edcpe.state.tags import KNOWN_FILTERS, OWNED_TAGS, filter_canonical
from edcpe.validate.checks import (
    EventsBlock,
    Finding,
    master_event_observations,
    parse_events_file,
    validate_events_content,
)
from edcpe.validate.filter_report import render_filter_report
from edcpe.write.runtime_git import PushError, is_git_repo
from edcpe.write.writer import (
    ContentError,
    PayloadError,
    _family_renderings,
    push_family,
    read_content,
    write_content,
)

# The 21 allowed filter names, sorted, for diagnosis messages.
_ALLOWED_FILTER_NAMES = ", ".join(sorted(KNOWN_FILTERS))

# A bare integer literal (optional leading minus; range checks decide whether
# a negative value is a refusal rather than a usage error).
_INT_RE = re.compile(r"-?\d+\Z")


def command_version(args: argparse.Namespace) -> int:
    """Print the release version and nothing else."""
    print(__version__)
    return 0


# ---------------------------------------------------------------------------
# Shared output helpers
# ---------------------------------------------------------------------------


def _diagnose(error: str, fix: str) -> int:
    """Report an error/fix refusal pair on stderr and return exit 1."""
    print(f"error: {error}", file=sys.stderr)
    print(f"fix: {fix}", file=sys.stderr)
    return 1


def _rules_usage(message: str) -> int:
    """Report a usage error: message on stderr, exit 2, empty stdout."""
    print(f"edcpe: {message}", file=sys.stderr)
    return 2


def _save_rules_or_refuse(rules: Rules, path) -> int:
    """``save_rules`` with an unwritable-state-dir diagnosis: exit 1, no traceback."""
    try:
        save_rules(path, rules)
    except OSError as exc:
        return _diagnose(
            f"cannot save the rules file {path}: {exc}",
            "check that the content root and its context/copilot-events "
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


def _selected_profile(args: argparse.Namespace) -> str | None:
    """Resolve the selected profile slug, or None after a stderr diagnosis.

    Covers :class:`ProfileError` (no active profile, missing profile, invalid
    slug, corrupt active pointer) so handlers return exit 1 without a
    traceback.
    """
    try:
        return resolve_profile(os.environ, getattr(args, "profile", None))
    except ProfileError as exc:
        _diagnose(exc.message, exc.fix)
        return None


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


# ---------------------------------------------------------------------------
# profile
# ---------------------------------------------------------------------------


def _profile_list(env: Mapping[str, str]) -> int:
    """Print one line per profile, marking the active one and showing labels."""
    try:
        active = read_active_profile(env)
    except ProfileError as exc:
        return _diagnose(exc.message, exc.fix)

    slugs = list_profiles(env)
    if not slugs:
        print("edcpe: no profiles")
        return 0
    for slug in slugs:
        try:
            rules = load_rules(config.profile_rules_path(env, slug))
        except RulesError:
            label = slug
        else:
            label = label_for(slug, rules)
        marker = "*" if slug == active else " "
        print(f"{marker} {slug} - {label}")
    return 0


def _profile(args: argparse.Namespace) -> int:
    """The profile handler: list, create and select personality profiles."""
    command = getattr(args, "profile_command", None)
    if command is None:
        return _rules_usage("a subcommand is required (list, new, use)")

    env = os.environ
    if command == "list":
        return _profile_list(env)
    if command == "new":
        try:
            new_profile(env, args.slug, args.label)
        except ProfileError as exc:
            return _diagnose(exc.message, exc.fix)
        except OSError as exc:
            return _diagnose(
                f"cannot create profile {args.slug!r}: {exc}",
                "check that the content root and its context/copilot-events "
                "folder exist and are writable, then run the command again",
            )
        print(f"edcpe: created profile: {args.slug.strip()}")
        return 0
    if command == "use":
        try:
            use_profile(env, args.slug)
        except ProfileError as exc:
            return _diagnose(exc.message, exc.fix)
        except OSError as exc:
            return _diagnose(
                f"cannot set the active profile to {args.slug!r}: {exc}",
                "check that the content root and its context/copilot-events "
                "folder exist and are writable, then run the command again",
            )
        print(f"edcpe: active profile: {args.slug.strip()}")
        return 0
    return _rules_usage(f"unknown profile subcommand {command!r}")


# ---------------------------------------------------------------------------
# rules
# ---------------------------------------------------------------------------


def _set_scalar(rules: Rules, path, key: str, raw: str) -> int:
    """Apply one ``rules set <key> <value>`` edit, validating the value.

    Type failures are usage errors (exit 2); range refusals are diagnosed
    refusals (exit 1) and leave the state file untouched. On success the new
    value is printed as ``edcpe: <key> = <json value>``.
    """
    if key in ("replace_shipped", "canon_as_reality"):
        parsed_bool = _parse_bool(raw)
        if parsed_bool is None:
            return _rules_usage(f"{key} expects true or false, got {raw!r}")
        setattr(rules, key, parsed_bool)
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
                "pass 0 or a positive integer (e.g. edcpe.py rules set "
                "target_total 10)",
            )
        rules.target_total = parsed_int
    else:  # label or language
        cleaned = raw.strip()
        if not cleaned:
            return _diagnose(
                f"{key} must be a non-empty string",
                f'pass a non-empty value (e.g. edcpe.py rules set {key} "...")',
            )
        setattr(rules, key, cleaned)

    status = _save_rules_or_refuse(rules, path)
    if status != 0:
        return status
    shown = json.dumps(getattr(rules, key), ensure_ascii=False)
    print(f"edcpe: {key} = {shown}")
    return 0


def _list_set(rules: Rules, path, key: str, items: list[str]) -> int:
    """Replace a list key with ``items``; no items clears the list.

    Blank (empty or whitespace-only) items are refused (exit 1). Items are
    stored stripped of surrounding whitespace.
    """
    cleaned: list[str] = []
    for item in items:
        if not item.strip():
            return _diagnose(
                f"{key} items must be non-empty strings, got {item!r}",
                f"pass one or more non-empty items (e.g. edcpe.py rules "
                f"list-set {key} dry clipped) or none to clear the list",
            )
        cleaned.append(item.strip())
    setattr(rules, key, cleaned)

    status = _save_rules_or_refuse(rules, path)
    if status != 0:
        return status
    print(f"edcpe: {key} = {json.dumps(cleaned, ensure_ascii=False)}")
    return 0


def _strip_at(pattern_arg: str) -> str:
    """A target override pattern with surrounding space and one leading @ gone."""
    pattern = pattern_arg.strip()
    if pattern.startswith("@"):
        pattern = pattern[1:].strip()
    return pattern


def _target_add(rules: Rules, path, pattern_arg: str, count_arg: str) -> int:
    """Append one target override; blank patterns and negative counts refuse."""
    pattern = _strip_at(pattern_arg)
    if not pattern:
        return _diagnose(
            "target override pattern must not be empty",
            "pass a non-empty glob pattern (e.g. edcpe.py rules "
            "target-add 'Event*' 12)",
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
            "pass 0 or greater (e.g. edcpe.py rules target-add 'Event*' 12)",
        )

    rules.target_overrides.append(
        TargetOverride(pattern=pattern, count=count)
    )
    status = _save_rules_or_refuse(rules, path)
    if status != 0:
        return status
    print(f"edcpe: target override: {pattern} = {count}")
    return 0


def _target_remove(rules: Rules, path, pattern_arg: str) -> int:
    """Remove the first override whose pattern matches exactly."""
    pattern = _strip_at(pattern_arg)
    for index, override in enumerate(rules.target_overrides):
        if override.pattern == pattern:
            del rules.target_overrides[index]
            status = _save_rules_or_refuse(rules, path)
            if status != 0:
                return status
            print(f"edcpe: removed target override: {override.pattern}")
            return 0
    return _diagnose(
        f"no such target override: {pattern_arg}",
        "list overrides with: edcpe.py rules show",
    )


def _targets(rules: Rules) -> int:
    """Print the resolved target table, theme balance and filter balance.

    Any tag-target problem or theme/filter balance problem prints as
    ``error:``/``fix:`` pairs and returns 1 with nothing on stdout. Advisory
    variation warnings print after the tables as ``warning:`` lines on stderr
    and never change the exit code.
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
    filter_planned, filter_problems = resolve_filter_balance(
        rules, phrase_total
    )
    balance_problems = list(theme_problems) + list(filter_problems)
    if balance_problems:
        for error, fix in balance_problems:
            _diagnose(error, fix)
        return 1

    for tag in OWNED_TAGS:
        target = targets[tag]
        pattern = matched_override(rules, tag)
        if pattern is not None:
            suffix = f"override: {pattern}"
        elif default_target_cap_applies(rules, tag):
            suffix = f"default, cap {default_target_cap(tag)}"
        else:
            suffix = "default"
        print(f"edcpe: {tag}: {target} ({suffix})")
    print(f"edcpe: {tag_count} tag(s), {phrase_total} phrase(s)")
    for theme in rules.themes:
        quota = theme_quotas[theme.name]
        if theme.count is not None:
            amount = f"count {theme.count}"
        else:
            amount = f"percent {_format_percent(theme.percent)}"
        print(f"edcpe: theme {theme.name}: {quota} phrase(s) ({amount})")
    print(f"edcpe: themed phrases: {sum(theme_quotas.values())}/{phrase_total}")
    if rules.filters:
        for filter_quota in rules.filters:
            canonical = filter_canonical(filter_quota.name)
            name = canonical if canonical is not None else filter_quota.name.strip()
            planned = filter_planned[name]
            if filter_quota.count is not None:
                amount = f"count {filter_quota.count}"
            else:
                amount = f"percent {_format_percent(filter_quota.percent)}"
            print(f"edcpe: filter {name}: {planned} line(s) ({amount})")
        print(
            "edcpe: filtered lines (filters may overlap): "
            f"{sum(filter_planned.values())}/{phrase_total}"
        )
    for warning in variation_warnings(rules, targets):
        print(f"warning: {warning}", file=sys.stderr)
    return 0


def _theme_add(rules: Rules, path, args: argparse.Namespace) -> int:
    """Add one theme; duplicate names and bad ranges are refusals (exit 1)."""
    name = args.name.strip()
    if not name:
        return _diagnose(
            "theme name must not be empty",
            'pass a non-empty name (e.g. edcpe.py rules theme-add traffic '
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
                "edit it with: edcpe.py rules theme-edit <name> ..., or "
                "remove it first with: edcpe.py rules theme-remove <name>",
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
    print(f"edcpe: added theme: {name}")
    return 0


def _theme_edit(rules: Rules, path, args: argparse.Namespace) -> int:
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
            "list themes with: edcpe.py rules show",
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
    print(f"edcpe: updated theme: {theme.name}")
    return 0


def _theme_remove(rules: Rules, path, name_arg: str) -> int:
    """Remove one theme by case-insensitive name; unknown is a refusal."""
    needle = name_arg.strip().lower()
    for index, theme in enumerate(rules.themes):
        if theme.name.strip().lower() == needle:
            del rules.themes[index]
            status = _save_rules_or_refuse(rules, path)
            if status != 0:
                return status
            print(f"edcpe: removed theme: {theme.name}")
            return 0
    return _diagnose(
        f"no such theme: {name_arg}",
        "list themes with: edcpe.py rules show",
    )


def _validate_filter_amount(
    args: argparse.Namespace,
) -> tuple[int | None, int | float | None, int]:
    """Validate ``--count``/``--percent``; return ``(count, percent, status)``.

    On a valid amount ``status`` is 0. On refusal it is 1 after printing the
    ``error:``/``fix:`` pair.
    """
    if args.count is not None:
        if args.count < 0:
            return (
                None,
                None,
                _diagnose(
                    f"filter count must be a non-negative integer, got "
                    f"{args.count}",
                    "pass 0 or greater with --count <n>",
                ),
            )
        return args.count, None, 0
    percent = _normalize_percent(args.percent)
    if not (0 < percent <= 100):
        return (
            None,
            None,
            _diagnose(
                f"filter percent must be greater than 0 and at most 100, got "
                f"{_format_percent(percent)}",
                "pass --percent with a value from 0 (exclusive) to 100",
            ),
        )
    return None, percent, 0


def _stored_filter_key(name: str) -> str:
    """The case-insensitive lookup key for one stored filter name."""
    canonical = filter_canonical(name)
    if canonical is not None:
        return canonical.lower()
    return name.strip().lower()


def _filter_add(rules: Rules, path, args: argparse.Namespace) -> int:
    """Add one filter quota under its canonical name; bad input refuses."""
    raw_name = args.name.strip()
    canonical = filter_canonical(raw_name)
    if canonical is None:
        return _diagnose(
            f"filter {raw_name!r} is not one of the 21 allowed filters",
            f"use one of: {_ALLOWED_FILTER_NAMES}",
        )
    lowered = canonical.lower()
    for existing in rules.filters:
        if _stored_filter_key(existing.name) == lowered:
            return _diagnose(
                f"filter {canonical!r} already exists",
                f"edit it with: edcpe.py rules filter-edit {canonical} "
                "--count <n> (or --percent <p>), or remove it first with: "
                f"edcpe.py rules filter-remove {canonical}",
            )

    count, percent, status = _validate_filter_amount(args)
    if status != 0:
        return status
    rules.filters.append(
        FilterQuota(name=canonical, count=count, percent=percent)
    )
    status = _save_rules_or_refuse(rules, path)
    if status != 0:
        return status
    amount = count if count is not None else percent
    print(
        f"edcpe: added filter: {canonical} = "
        f"{json.dumps(amount, ensure_ascii=False)}"
    )
    return 0


def _filter_edit(rules: Rules, path, args: argparse.Namespace) -> int:
    """Edit one filter quota in place; --count clears percent and vice versa."""
    raw_name = args.name.strip()
    canonical = filter_canonical(raw_name)
    if canonical is None:
        return _diagnose(
            f"filter {raw_name!r} is not one of the 21 allowed filters",
            f"use one of: {_ALLOWED_FILTER_NAMES}",
        )
    lowered = canonical.lower()
    index = next(
        (
            position
            for position, quota in enumerate(rules.filters)
            if _stored_filter_key(quota.name) == lowered
        ),
        None,
    )
    if index is None:
        return _diagnose(
            f"no such filter: {args.name}",
            "list filters with: edcpe.py rules show",
        )

    count, percent, status = _validate_filter_amount(args)
    if status != 0:
        return status
    quota = rules.filters[index]
    quota.name = canonical
    quota.count = count
    quota.percent = percent
    status = _save_rules_or_refuse(rules, path)
    if status != 0:
        return status
    print(f"edcpe: updated filter: {quota.name}")
    return 0


def _filter_remove(rules: Rules, path, name_arg: str) -> int:
    """Remove one filter by case-insensitive canonical name; unknown refuses."""
    raw_name = name_arg.strip()
    canonical = filter_canonical(raw_name)
    needle = canonical.lower() if canonical is not None else raw_name.lower()
    for index, quota in enumerate(rules.filters):
        if _stored_filter_key(quota.name) == needle:
            del rules.filters[index]
            status = _save_rules_or_refuse(rules, path)
            if status != 0:
                return status
            stored_canonical = filter_canonical(quota.name)
            removed_name = (
                stored_canonical if stored_canonical is not None else quota.name
            )
            print(f"edcpe: removed filter: {removed_name}")
            return 0
    return _diagnose(
        f"no such filter: {name_arg}",
        "list filters with: edcpe.py rules show",
    )


def _rules(args: argparse.Namespace) -> int:
    """The rules handler: read-modify-write the selected profile's rules file.

    The profile comes from ``--profile``, ``EDCPE_PROFILE`` or the active
    pointer; its rules file lives at
    ``<content_root>/context/copilot-events/profiles/<slug>.json``. Pure usage
    errors are rejected before the profile is resolved or the file is read; a
    corrupt file is a refusal: :class:`RulesError` becomes a stderr diagnosis
    and exit 1, never a traceback.
    """
    command = getattr(args, "rules_command", None)
    if command is None:
        return _rules_usage(
            "a subcommand is required (show, set, list-set, target-add, "
            "target-remove, targets, theme-add, theme-edit, theme-remove, "
            "filter-add, filter-edit, filter-remove)"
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

    slug = _selected_profile(args)
    if slug is None:
        return 1
    path = config.profile_rules_path(os.environ, slug)
    try:
        rules = load_rules(path)
    except RulesError as exc:
        print(f"edcpe: {exc}", file=sys.stderr)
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
    if command == "filter-add":
        return _filter_add(rules, path, args)
    if command == "filter-edit":
        return _filter_edit(rules, path, args)
    if command == "filter-remove":
        return _filter_remove(rules, path, args.name)
    return _rules_usage(f"unknown rules subcommand {command!r}")


# ---------------------------------------------------------------------------
# doctor
# ---------------------------------------------------------------------------


def _report_line(
    label: str, ok: bool, detail: str, hint: str | None = None
) -> bool:
    """Print one ``OK``/``FAIL`` doctor line; FAIL adds a ``fix:`` hint."""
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
    ``fix:`` hint. Optional state and files (master, profiles, rules,
    generated, live) that simply do not exist yet are bare ``WARN`` lines and
    never move the exit code; a corrupt rules file or a corrupt active profile
    pointer is a FAIL. After the custom files folder check (when the folder
    exists) a ``runtime repo`` line reports whether that folder is a git
    repository (``OK`` with auto-commit on/off) or not (``WARN``: push keeps
    timestamped backups under ``<state_dir>/backups``); the WARN never moves
    the exit code.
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
            "set EDCPE_CONTENT_ROOT (or EDCG_CONTENT_DEFINITIONS_ROOT) to an "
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
            "set EDCPE_EDCOPILOT_ROOT (or EDCG_EDCOPILOT_ROOT) to EDCoPilot's "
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
            "check that EDCPE_EDCOPILOT_ROOT points at EDCoPilot",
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

    profiles = list_profiles(env)
    try:
        active = read_active_profile(env)
    except ProfileError as exc:
        passed &= _report_line("profiles", False, exc.message, exc.fix)
    else:
        if not profiles:
            _warn_line(
                "profiles", f"none ({config.profiles_dir_path(env)})"
            )
        else:
            active_text = active if active is not None else "none"
            passed &= _report_line(
                "profiles",
                True,
                f"{len(profiles)} profile(s), active: {active_text}",
            )

    try:
        slug = resolve_profile(env, getattr(args, "profile", None))
    except ProfileError:
        slug = None
    if slug is None:
        _warn_line("rules", "no profile selected")
        _warn_line("generated", "not found (no profile)")
    else:
        rules_path = config.profile_rules_path(env, slug)
        try:
            rules = load_rules(rules_path)
        except RulesError as exc:
            passed &= _report_line(
                "rules",
                False,
                str(exc),
                "repair or remove the corrupt rules file, then configure the "
                "rules again with the edcpe rules commands",
            )
        else:
            problems = rules_problems(rules, OWNED_TAGS)
            if problems:
                _warn_line("rules", problems[0][0])
            else:
                passed &= _report_line("rules", True, str(rules_path))

        family = config.family_file_path(env, slug)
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
# validate
# ---------------------------------------------------------------------------


def _validate(args: argparse.Namespace) -> int:
    """The validate handler: check the selected profile's family file.

    The target is the generated family file by default — the file this skill
    authors — or the live SpeechExtensions custom file with ``--live``, the
    file EDCoPilot actually loads. Exit 1 when any error-level finding exists,
    0 when clean (warnings alone do not fail). A missing target file validates
    as empty text; bytes that are not valid UTF-8 are an error-level
    ``encoding`` finding; a corrupt rules file prints any accumulated findings
    and then the ``edcpe:`` diagnosis, exit 1.
    """
    env = dict(os.environ)
    slug = _selected_profile(args)
    if slug is None:
        return 1
    findings: list[Finding] = []

    live = bool(getattr(args, "live", False))
    target = (
        config.speech_extensions_custom_file_path(env)
        if live
        else config.family_file_path(env, slug)
    )
    text: str | None = None
    try:
        text = target.read_text(encoding="utf-8-sig")
    except FileNotFoundError:
        text = ""  # a missing file validates as empty text
    except OSError as exc:
        return _diagnose(
            f"cannot read the copilot events file {target}: {exc}",
            "check that the copilot events file path exists and is readable, "
            "then run validate again",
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
        rules = load_rules(config.profile_rules_path(env, slug))
    except RulesError as exc:
        # Nothing may be silently dropped: the accumulated findings (e.g. an
        # encoding error) print before the refusal diagnosis.
        for finding in findings:
            print(f"{finding.level}: {finding.message}", file=sys.stderr)
        print(f"edcpe: {exc}", file=sys.stderr)
        return 1

    master_tokens, master_present = master_event_observations(
        config.speech_extensions_master_file_path(env)
    )
    if text is not None:
        findings.extend(
            validate_events_content(
                text,
                rules,
                master_tokens=master_tokens,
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
    on a fresh content root with no explicit ``--profile``, no
    ``EDCPE_PROFILE``, no active pointer and no profiles at all, the empty
    document is printed with ``profile: null`` and exit 0. Parse findings print
    as ``error:`` lines on stderr and exit 1 with empty stdout; an unreadable
    or undecodable file is diagnosed without a traceback.
    """
    env = dict(os.environ)
    explicit = getattr(args, "profile", None)
    if not (
        isinstance(explicit, str) and explicit.strip()
    ) and config.profile_flag_value(env) is None:
        try:
            active = read_active_profile(env)
        except ProfileError as exc:
            return _diagnose(exc.message, exc.fix)
        if active is None and not list_profiles(env):
            document = {
                "present": False,
                "profile": None,
                "family_path": None,
                "blocks": [],
                "tags": {},
            }
            print(json.dumps(document, indent=2, ensure_ascii=False))
            return 0
    slug = _selected_profile(args)
    if slug is None:
        return 1
    family_path = config.family_file_path(env, slug)
    try:
        result = read_content(family_path)
    except ContentError as exc:
        for finding in exc.findings:
            print(f"{finding.level}: {finding.message}", file=sys.stderr)
        return _diagnose(
            f"cannot read the generated copilot family file {family_path}",
            "fix the findings above (edit the payload and rerun edcpe.py "
            "write, or adjust the rules), then run content again",
        )
    except (OSError, UnicodeDecodeError) as exc:
        return _diagnose(
            f"cannot read the generated copilot family file: {exc}",
            "check the generated copilot family file path and its "
            "permissions, then run content again",
        )

    document = {
        "present": result.present,
        "profile": slug,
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
# filter-report
# ---------------------------------------------------------------------------


def _filter_report(args: argparse.Namespace) -> int:
    """The filter-report handler: simulate the personality settings.

    Reads the selected profile's rules and family file, refuses rules
    problems, a missing/corrupt family file and unknown or empty ``--tag``
    requests, then prints the ``render_filter_report`` lines. Warnings never
    change the exit code (always 0 on success).
    """
    env = dict(os.environ)
    slug = _selected_profile(args)
    if slug is None:
        return 1
    try:
        rules = load_rules(config.profile_rules_path(env, slug))
    except RulesError as exc:
        return _diagnose(
            f"{exc}",
            "repair or remove the rules file, then configure the rules again "
            "with the edcpe rules commands",
        )
    problems = rules_problems(rules, OWNED_TAGS)
    if problems:
        for error, fix in problems:
            _diagnose(error, fix)
        return 1

    family_path = config.family_file_path(env, slug)
    try:
        result = read_content(family_path)
    except ContentError as exc:
        for finding in exc.findings:
            print(f"{finding.level}: {finding.message}", file=sys.stderr)
        return _diagnose(
            f"cannot read the generated copilot family file {family_path}",
            "fix the findings above (edit the payload and rerun edcpe.py "
            "write, or adjust the rules), then run filter-report again",
        )
    except (OSError, UnicodeDecodeError) as exc:
        return _diagnose(
            f"cannot read the generated copilot family file: {exc}",
            "check the generated copilot family file path and its "
            "permissions, then run filter-report again",
        )
    if not result.present:
        return _diagnose(
            f"generated copilot family file not found: {family_path}",
            "run edcpe.py write --payload <file> first to generate the "
            "profile family file, then run filter-report again",
        )

    tag = getattr(args, "tag", None)
    if tag is not None:
        tag = tag.strip()
        if tag.startswith("@"):
            tag = tag[1:].strip()
        if tag not in OWNED_TAGS:
            return _diagnose(
                f"unknown tag @{tag}",
                "pass one of the owned copilot-events tags (with or without a "
                "leading @), or omit --tag to report every tag",
            )
        if not any(block.tag == tag for block in result.blocks):
            return _diagnose(
                f"tag @{tag} has no content in the family file",
                "generate that tag with edcpe.py write, or omit --tag to "
                "report every tag",
            )

    blocks = [
        EventsBlock(
            tag=block.tag,
            tag_line=0,
            known=True,
            attribution_state="valid",
            attribution=None,
            content_lines=[
                (index + 1, line) for index, line in enumerate(block.lines)
            ],
        )
        for block in result.blocks
    ]
    if tag is not None:
        blocks = [block for block in blocks if block.tag == tag]

    lines = render_filter_report(
        slug, label_for(slug, rules), rules, blocks, only_tag=tag
    )
    for line in lines:
        print(line)
    return 0


# ---------------------------------------------------------------------------
# write
# ---------------------------------------------------------------------------


def _write(args: argparse.Namespace) -> int:
    """The write handler: validate the payload and write the family file.

    Exit 0 on success; 1 on refusal — a missing active profile, an unreadable
    or non-JSON payload, a corrupt rules file, an invalid payload or rendered
    content (aggregated ``error:``/``fix:`` lines on stderr), or an unwritable
    target, never a traceback; 2 on usage error (argparse owns the required
    ``--payload`` flag). Nothing is written on any refusal. Warning-level
    validation findings print on stderr as ``warning:`` lines before the
    success line and never change the exit code or stdout.
    """
    env = dict(os.environ)
    slug = _selected_profile(args)
    if slug is None:
        return 1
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

    try:
        rules = load_rules(config.profile_rules_path(env, slug))
    except RulesError as exc:
        return _diagnose(
            f"{exc}",
            "repair or remove the rules file, then configure the rules again "
            "with the edcpe rules commands",
        )

    master_tokens, master_present = master_event_observations(
        config.speech_extensions_master_file_path(env)
    )
    family_path = config.family_file_path(env, slug)
    try:
        result = write_content(
            payload,
            family_path=family_path,
            rules=rules,
            master_tokens=master_tokens,
            master_present=master_present,
            default_prompted_by=config.commander_name(env),
            version=__version__,
        )
    except PayloadError as exc:
        for error, fix in exc.errors:
            _diagnose(error, fix)
        return 1
    except ContentError as exc:
        for finding in exc.findings:
            print(f"{finding.level}: {finding.message}", file=sys.stderr)
        return _diagnose(
            f"cannot read the generated copilot family file {family_path}",
            "fix the findings above, then write again",
        )
    except (OSError, UnicodeDecodeError) as exc:
        return _diagnose(
            f"cannot write the generated copilot family file: {exc}",
            "check the content root and its generated/ and "
            "context/copilot-events folders, then write again",
        )

    for warning in result.warnings:
        print(f"warning: {warning}", file=sys.stderr)
    phrase_count = sum(result.tags.values())
    print(
        f"edcpe: wrote {result.blocks_written} tag block(s), "
        f"{phrase_count} phrase(s); file: {result.file_path}"
    )
    return 0


# ---------------------------------------------------------------------------
# push
# ---------------------------------------------------------------------------


def _push(args: argparse.Namespace) -> int:
    """The push handler: re-validate the family file and deploy it.

    Refuses (exit 1, ``error:``/``fix:`` on stderr) when the active profile is
    missing, the selected profile's family file is unreadable or not UTF-8,
    the rules file is corrupt, or :func:`validate_events_content` reports any
    error-level finding (findings print first, then the refusal diagnosis).
    Those refusals happen before :func:`push_family`, so the live file and any
    runtime repository stay untouched. Warning-level findings from the
    pre-push validation print on stderr as ``warning:`` lines before pushing
    and never change the exit code or stdout. On success one summary line
    prints to stdout: unchanged, runtime commit, backup, auto-commit disabled,
    or no previous live content.
    """
    env = dict(os.environ)
    slug = _selected_profile(args)
    if slug is None:
        return 1
    family = config.family_file_path(env, slug)
    live = config.speech_extensions_custom_file_path(env)

    findings: list[Finding] = []
    text: str | None = None
    try:
        text = family.read_text(encoding="utf-8-sig")
    except FileNotFoundError:
        text = ""  # same as _validate family mode: missing is empty text
    except OSError as exc:
        return _diagnose(
            f"cannot read the copilot events file {family}: {exc}",
            "check that the copilot events family file path exists and is "
            "readable, then run push again",
        )
    except UnicodeDecodeError as exc:
        findings.append(
            Finding(
                "error",
                "encoding",
                f"{family} is not valid UTF-8: {exc}",
            )
        )

    try:
        rules = load_rules(config.profile_rules_path(env, slug))
    except RulesError as exc:
        for finding in findings:
            print(f"{finding.level}: {finding.message}", file=sys.stderr)
        print(f"edcpe: {exc}", file=sys.stderr)
        return 1

    master_tokens, master_present = master_event_observations(
        config.speech_extensions_master_file_path(env)
    )
    if text is not None:
        findings.extend(
            validate_events_content(
                text,
                rules,
                master_tokens=master_tokens,
                master_present=master_present,
                live=False,
            )
        )
    if any(finding.level == "error" for finding in findings):
        for finding in findings:
            print(f"{finding.level}: {finding.message}", file=sys.stderr)
        return _diagnose(
            "refusing to push: the generated copilot family file does not "
            "validate",
            "fix the findings above (edit the payload and rerun edcpe.py "
            "write, or adjust the rules), then validate and push again",
        )
    for finding in findings:
        print(f"warning: {finding.message}", file=sys.stderr)

    try:
        result = push_family(
            family,
            live,
            config.state_dir(env) / "backups",
            auto_commit=config.auto_commit(env),
            co_author=getattr(args, "co_author", None),
        )
    except FileNotFoundError:
        return _diagnose(
            f"generated copilot family file not found: {family}",
            "run edcpe.py write --payload <file> first to generate the "
            "profile family file, then push",
        )
    except PushError as exc:
        return _diagnose(exc.error, exc.fix)
    except (OSError, UnicodeDecodeError) as exc:
        return _diagnose(
            f"cannot push the generated copilot family file to {live}: {exc}",
            "check that the EDCoPilot root and its User custom files folder "
            "exist and are writable, close EDCoPilot, then push again",
        )

    if result.unchanged:
        print(
            f"edcpe: live copilot blocks already up to date "
            f"({result.blocks_written} block(s)); no backup or commit"
        )
    elif result.commit_hash is not None:
        print(
            f"edcpe: pushed {result.blocks_written} tag block(s); runtime "
            f"commit: {result.commit_hash}"
        )
    elif result.backup_path is not None:
        print(
            f"edcpe: pushed {result.blocks_written} tag block(s); backup: "
            f"{result.backup_path}"
        )
    elif result.runtime_repo and not config.auto_commit(env):
        print(
            f"edcpe: pushed {result.blocks_written} tag block(s); "
            "auto-commit disabled: commit the live file in the runtime "
            "repository"
        )
    else:
        print(
            f"edcpe: pushed {result.blocks_written} tag block(s); no previous "
            "live content to back up"
        )
    return 0


# ---------------------------------------------------------------------------
# status
# ---------------------------------------------------------------------------


def _status_rules_line(env, slug: str) -> str:
    """One prose line describing the selected profile's rules state."""
    rules_path = config.profile_rules_path(env, slug)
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
        f"{len(rules.filters)} filter(s), {mode})"
    )


def _status_generated_line(env, slug: str) -> str:
    """One prose line describing the selected profile's generated family."""
    family_path = config.family_file_path(env, slug)
    try:
        result = read_content(family_path)
    except ContentError as exc:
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


def _status_live_line(env, slug: str) -> str:
    """One prose line comparing the live file with the selected family."""
    live_path = config.speech_extensions_custom_file_path(env)
    family_path = config.family_file_path(env, slug)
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
    """The status handler: prose lines, always exit 0.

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
    try:
        active = read_active_profile(env)
    except ProfileError as exc:
        active_text = f"invalid ({exc.message})"
    else:
        active_text = active if active is not None else "none"
    print(
        f"profiles: {len(list_profiles(env))} profile(s), "
        f"active: {active_text}"
    )

    try:
        slug = resolve_profile(env, getattr(args, "profile", None))
    except ProfileError:
        slug = None
    if slug is None:
        print("rules: not configured (no profile)")
        print("generated: missing (no profile)")
        print("live: missing (no profile)")
        return 0
    print(_status_rules_line(env, slug))
    print(_status_generated_line(env, slug))
    print(_status_live_line(env, slug))
    return 0


# ---------------------------------------------------------------------------
# Parser
# ---------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="edcpe",
        description=(
            "EDCoPilot copilot-events commands\n\n"
            "Example: edcpe.py profile list (also: edcpe.py profile new "
            "<slug> [--label <text>], edcpe.py profile use <slug>, "
            "edcpe.py rules show)."
        ),
        epilog="Exit codes: 0 success, 1 refused/findings, 2 usage error.",
    )
    parser.add_argument(
        "--profile",
        default=None,
        metavar="SLUG",
        help=(
            "profile slug to use instead of EDCPE_PROFILE or the active "
            "pointer"
        ),
    )
    subparsers = parser.add_subparsers(
        dest="command",
        metavar="<command>",
        help="Available commands; each one's --help documents its flags",
    )

    profile_parser = subparsers.add_parser(
        "profile",
        help="List, create and select personality profiles",
        epilog=(
            "Example: edcpe.py profile list (also: profile new <slug> "
            "[--label <text>], profile use <slug>). Exit codes: 0 success, "
            "1 refused, 2 usage error."
        ),
    )
    profile_parser.set_defaults(func=_profile)
    profile_subs = profile_parser.add_subparsers(
        dest="profile_command", metavar="<subcommand>"
    )

    profile_subs.add_parser(
        "list",
        help="List profiles with the active marker and label",
    )

    profile_new_parser = profile_subs.add_parser(
        "new",
        help="Create a profile from the default rules",
    )
    profile_new_parser.add_argument("slug")
    profile_new_parser.add_argument("--label", default=None)

    profile_use_parser = profile_subs.add_parser(
        "use",
        help="Set the active profile pointer",
    )
    profile_use_parser.add_argument("slug")

    rules_parser = subparsers.add_parser(
        "rules",
        help="Show and edit the selected profile's rules file",
        epilog=(
            "Example: edcpe.py rules show (also: rules set, rules list-set, "
            "rules target-add, rules target-remove, rules targets, rules "
            "theme-add, rules theme-edit, rules theme-remove, rules "
            "filter-add, rules filter-edit, rules filter-remove). Exit "
            "codes: 0 success, 1 refused, 2 usage error."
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
        "targets",
        help="Print the resolved per-tag target table, theme and filter balance",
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

    filter_add_parser = rules_subs.add_parser(
        "filter-add", help="Add a filter quota (count or percent)"
    )
    filter_add_parser.add_argument("name")
    filter_add_amount = filter_add_parser.add_mutually_exclusive_group(
        required=True
    )
    filter_add_amount.add_argument("--count", type=int)
    filter_add_amount.add_argument("--percent", type=float)

    filter_edit_parser = rules_subs.add_parser(
        "filter-edit", help="Edit an existing filter quota in place"
    )
    filter_edit_parser.add_argument("name")
    filter_edit_amount = filter_edit_parser.add_mutually_exclusive_group(
        required=True
    )
    filter_edit_amount.add_argument("--count", type=int)
    filter_edit_amount.add_argument("--percent", type=float)

    filter_remove_parser = rules_subs.add_parser(
        "filter-remove", help="Remove a filter quota by name"
    )
    filter_remove_parser.add_argument("name")

    doctor_parser = subparsers.add_parser(
        "doctor",
        help=(
            "Check the environment, roots and profile state "
            "(OK/FAIL/WARN lines)"
        ),
        epilog=(
            "Example: edcpe.py doctor (checks Python, both roots, the custom "
            "files folder, runtime repo, master, profiles, rules, generated "
            "and live state). Exit codes: 0 no FAIL, 1 any FAIL."
        ),
    )
    doctor_parser.set_defaults(func=_doctor)

    status_parser = subparsers.add_parser(
        "status",
        help=(
            "Print the profile rules, generated and live state "
            "(always exits 0)"
        ),
        epilog=(
            "Example: edcpe.py status (prose lines: roots, profiles, rules, "
            "generated, live)."
        ),
    )
    status_parser.set_defaults(func=_status)

    content_parser = subparsers.add_parser(
        "content",
        help="Print the selected profile's generated family content as JSON",
        epilog=(
            "Example: edcpe.py content (prints present, profile, "
            "family_path, blocks and per-tag phrase counts)."
        ),
    )
    content_parser.set_defaults(func=_content)

    validate_parser = subparsers.add_parser(
        "validate",
        help=(
            "Validate the selected profile's family file "
            "(findings on stderr)"
        ),
        epilog=(
            "Example: edcpe.py validate --live (validates this skill's "
            "attributed blocks in the live SpeechExtensions custom file). "
            "Exit codes: 0 clean, 1 findings, 2 usage error."
        ),
    )
    validate_parser.add_argument(
        "--live",
        action="store_true",
        help=(
            "validate the live SpeechExtensions custom file instead of the "
            "selected profile's generated family file"
        ),
    )
    validate_parser.set_defaults(func=_validate)

    filter_report_parser = subparsers.add_parser(
        "filter-report",
        help=(
            "Simulate every Ship AI Personality setting over the family file"
        ),
        epilog=(
            "Example: edcpe.py filter-report --tag "
            "FSSEarthlikeWorldDiscovered (prints per-filter usage, setting "
            "rows and silence warnings). "
            "Exit codes: 0 report printed, 1 refused, 2 usage error."
        ),
    )
    filter_report_parser.add_argument(
        "--tag",
        default=None,
        metavar="TAG",
        help="report one owned tag (leading @ optional)",
    )
    filter_report_parser.set_defaults(func=_filter_report)

    write_parser = subparsers.add_parser(
        "write",
        help=(
            "Write a payload into the selected profile's generated family file"
        ),
        epilog=(
            "Example: edcpe.py write --payload <file> (or pass - to read the "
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
            "Re-validate the selected profile's family file and surgically "
            "deploy it to the live SpeechExtensions custom file"
        ),
        description=(
            "Re-validate the selected profile's generated family file and "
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
            'Example: edcpe.py push --co-author "<harness> (<models>) '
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
