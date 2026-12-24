"""CLI entry point for the EDCoPilot canned-phrases skill.

Every subcommand is a thin, scriptable wrapper around one function in the
``edcph`` package. Exit codes: 0 success, 1 refused/findings, 2 usage error;
a usage error's message goes to stderr, so stdout stays parseable. argparse
owns the parse-error exit (2, message on stderr); the ``version`` subcommand
prints the release version, ``doctor`` checks the local environment, ``scan``
prints the journal coverage report as JSON on stdout, ``rules`` shows and
edits the persistent rules state file, ``validate`` checks the generated
family file (or the live custom file with ``--live``), printing aggregated
``error:``/``warning:`` findings to stderr
(exit 1 when any error-level finding exists), ``write`` renders a payload's
managed blocks into the generated family file, refusing an invalid payload
with aggregated ``error:``/``fix:`` lines on stderr (exit 1), and ``push``
deploys the generated family file into the live custom file, backing it up
first.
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

from edcph import __version__
from edcph.common import config
from edcph.install.writer import (
    PayloadError,
    push_family,
    refresh_generated_readme,
    write_family,
)
from edcph.scan import coverage, journal
from edcph.state import rules as rules_state
from edcph.state.rules import RulesError, load_rules, save_rules
from edcph.validate.checks import (
    Finding,
    master_builtin_tokens,
    master_token_names,
    parse_custom_file,
    validate_file,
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
    print(f"{'OK  ' if ok else 'FAIL'} {label}: {detail}")
    if not ok and hint:
        print(f"     fix: {hint}")
    return ok


def _warn_line(label: str, detail: str) -> None:
    print(f"WARN {label}: {detail}")


def _env_source(env: Mapping[str, str], names: tuple[str, ...]) -> str | None:
    """The first of ``names`` the environment supplies, else None."""
    for name in names:
        if config.env_value(env, name) is not None:
            return name
    return None


def command_doctor(args: argparse.Namespace) -> int:
    """One line per check; exit 1 when anything fails.

    Mirrors the sibling skill's doctor shape: ``OK  label: detail`` /
    ``FAIL label: detail`` status lines with an indented ``fix:`` hint under
    failures, plus bare ``WARN label: ...`` lines for the informational
    checks (journal, custom/master/rules files) that never move the exit code.

    A content root still holding the v1 top-level ``phrases/`` or ``systems/``
    directory is a FAIL naming the one-time migration hints (Review Focus #2):
    the v2 layout moves the rules under ``context/``, and no automatic
    migration happens.
    """
    passed = True

    major, minor = sys.version_info.major, sys.version_info.minor
    passed &= _report_line(
        "python",
        (major, minor) >= (3, 12),
        f"Python {platform.python_version()} (3.14 or newer required)",
        "install Python 3.14 or newer and run the script with it",
    )

    root = config.edcopilot_root(os.environ)
    source = _env_source(os.environ, config.EDCOPILOT_ROOT_ENV_NAMES)
    source_label = source if source is not None else "default"
    if root.is_dir():
        passed &= _report_line(
            "edcopilot root", True, f"{root} (source: {source_label})"
        )
    else:
        passed &= _report_line(
            "edcopilot root",
            False,
            f"{root} does not exist (source: {source_label})",
            "set EDCPH_EDCOPILOT_ROOT (or EDCG_EDCOPILOT_ROOT) to "
            "EDCoPilot's root",
        )

    # The content root governs where the rules file lives; like the sibling
    # skill's doctor, an unresolvable or unwritable root is a FAIL, probed
    # with a real temp file (os.access is unreliable on Windows). A root that
    # is writable but still holds the v1 top-level ``phrases/`` or ``systems/``
    # directory is refused with the one-time migration hints: the v2 layout
    # nests the rules under ``context/``, and migrating is a manual act.
    content_root = config.content_root(os.environ)
    source = _env_source(os.environ, config.CONTENT_ROOT_ENV_NAMES)
    source_label = source if source is not None else "default"
    try:
        config.probe_writable(content_root)
    except config.ContentRootError as exc:
        passed &= _report_line(
            "content root",
            False,
            str(exc),
            "set EDCPH_CONTENT_ROOT (or EDCG_CONTENT_DEFINITIONS_ROOT) to an "
            "existing writable directory, or run from the content repo",
        )
    else:
        if config.old_layout_dirs(os.environ):
            passed &= _report_line(
                "content root",
                False,
                "v1 layout detected: migrate once before authoring - "
                "`git mv phrases context/npc-phrases` and "
                "`git mv systems context/systems`",
            )
        else:
            passed &= _report_line(
                "content root", True, f"{content_root} (source: {source_label})"
            )

    journal = config.journal_dir(os.environ)
    if journal.is_dir():
        passed &= _report_line("journal", True, str(journal))
    else:
        # WARN instead of FAIL - journal visibility is informational, not a failure
        _warn_line("journal", "not found - set EDCPH_JOURNAL_DIR or check Saved Games")

    for label, path in (
        ("custom file", config.custom_file_path(os.environ)),
        ("master file", config.master_file_path(os.environ)),
        ("rules file", config.rules_file_path(os.environ)),
    ):
        if path.is_file():
            passed &= _report_line(label, True, str(path))
        else:
            # WARN instead of FAIL - these may legitimately not exist yet
            _warn_line(label, f"not found - {path}")

    return 0 if passed else 1


# ---------------------------------------------------------------------------
# scan
# ---------------------------------------------------------------------------


def _scan(args: argparse.Namespace) -> int:
    """The scan handler: one JSON report on stdout, exit 0 (Review Focus #1).

    ``--journal-dir`` / ``--edcopilot-root`` feed the same env mapping the
    Task 2 resolvers read, so a flag behaves exactly as if the corresponding
    EDCPH_* variable were set (and an empty value is as good as unset, per
    :func:`edcph.common.config.env_value`). An empty or missing journal
    directory is a valid result, not an error; one unreadable journal file is
    skipped, not fatal (ruling 2).
    """
    env = dict(os.environ)
    if args.journal_dir is not None:
        env[config.JOURNAL_DIR_ENV_NAMES[0]] = args.journal_dir
    if args.edcopilot_root is not None:
        env[config.EDCOPILOT_ROOT_ENV_NAMES[0]] = args.edcopilot_root

    try:
        files = journal.find_journal_files(config.journal_dir(env))
    except OSError:
        files = []  # a vanished journal directory is an empty scan

    npc_texts: list[str] = []
    channels: dict[str, int] = {}
    for path in files:
        try:
            npc_texts.extend(journal.iter_npc_texts([path]))
            for channel, count in journal.channel_counts([path]).items():
                channels[channel] = channels.get(channel, 0) + count
        except OSError:
            continue  # one unreadable or locked journal must not kill the scan

    # Ruling 3: templated texts go to templated_families, never to
    # new_fixed_phrases — so the coverage numbers count fixed texts only.
    # The fixed population is stripped and de-duplicated before the diff, so
    # ruling 4's equation new == scanned - covered == len(new_fixed_phrases)
    # holds by construction.
    fixed = list(
        dict.fromkeys(
            text.strip()
            for text in journal.distinct_texts(npc_texts)
            if journal.classify(text) == "fixed"
        )
    )
    covered_keys = coverage.associate_keys(config.custom_file_path(env))
    new_fixed_phrases = coverage.uncovered(fixed, covered_keys)
    covered = sum(1 for text in fixed if text in covered_keys)

    report = {
        "new_fixed_phrases": new_fixed_phrases,
        "templated_families": journal.templated_families(npc_texts),
        "channel_counts": channels,
        "coverage": {
            "scanned": len(fixed),
            "covered": covered,
            "new": len(new_fixed_phrases),
        },
    }
    print(json.dumps(report))
    return 0


def cmd_scan(argv: list[str]) -> int:
    """The scan subcommand from a raw argv list, e.g. ``["scan", ...]``.

    Parses with the CLI's own parser, so a bad flag exits 2 with the message
    on stderr and nothing on stdout. ``argv`` must name the scan subcommand;
    the parsed namespace is handed to :func:`_scan`.
    """
    args = build_parser().parse_args(argv)
    return _scan(args)


# ---------------------------------------------------------------------------
# rules
# ---------------------------------------------------------------------------

# Keys ``rules set`` accepts a single value for, and how each parses.
_SETTABLE_KEYS = (
    "target_total",
    "include_original",
    "themes",
    "references",
    "lore",
    "filters",
    "content_limits",
)


def _rules_usage(message: str) -> int:
    """Report a rules usage error: message on stderr, exit 2, empty stdout."""
    print(f"edcph rules: {message}", file=sys.stderr)
    return 2


# F-5: a target_total value must be a bare non-negative integer literal.
# ``int()`` would accept "1_000", "+5", and whitespace-padded values; the
# strict pattern rejects all of them, and a negative value is a diagnosed
# refusal (exit 1) rather than a silent disable of the count check.
_TARGET_TOTAL_RE = re.compile(r"\d+\Z")
_NEGATIVE_INT_RE = re.compile(r"-\d+\Z")


def _save_rules_or_refuse(rules, path) -> int:
    """``save_rules`` with an unwritable-state-dir diagnosis: exit 1, no traceback."""
    try:
        save_rules(path, rules)
    except OSError as exc:
        print(f"error: cannot save the rules file {path}: {exc}", file=sys.stderr)
        print(
            "fix: check that the state directory exists and is writable, "
            "then run the command again",
            file=sys.stderr,
        )
        return 1
    return 0


def _set_scalar(rules, path, key: str, value: str) -> int:
    """Apply one ``rules set <key> <value>`` edit, validating the value.

    ``target_total`` must be a bare non-negative integer (F-5: strict
    ``\\d+``, no sign, underscores, or padding — a negative value is a
    diagnosed refusal, exit 1) and ``include_original`` as a boolean
    (true/false/1/0, case-insensitive); anything else is a usage error (2)
    with the message on stderr. List keys take comma-separated values;
    ``content_limits`` takes the raw string. An ``OSError`` from the save
    (an unwritable state directory) becomes a diagnosed refusal, never a
    traceback.
    """
    try:
        if key == "target_total":
            if not _TARGET_TOTAL_RE.match(value):
                if _NEGATIVE_INT_RE.match(value):
                    print(
                        f"error: target_total must not be negative, got {value!r}",
                        file=sys.stderr,
                    )
                    print(
                        "fix: pass a non-negative integer (e.g. "
                        "edcph rules set target_total 20)",
                        file=sys.stderr,
                    )
                    return 1
                return _rules_usage(
                    f"target_total expects a non-negative integer, got {value!r}"
                )
            rules.target_total = int(value)
        elif key == "include_original":
            lowered = value.strip().lower()
            if lowered in ("true", "1"):
                rules.include_original = True
            elif lowered in ("false", "0"):
                rules.include_original = False
            else:
                return _rules_usage(
                    f"include_original expects true/false/1/0, got {value!r}"
                )
        elif key in rules_state.LIST_KEYS:
            members = [part.strip() for part in value.split(",") if part.strip()]
            setattr(rules, key, members)
        elif key == "content_limits":
            rules.content_limits = value
    except ValueError:
        return _rules_usage(f"{key} expects an integer, got {value!r}")
    return _save_rules_or_refuse(rules, path)


def _target_add(rules, path, pattern: str, count: str) -> int:
    """Append a per-family target override, or update one in place.

    The pattern is a case-insensitive fnmatch glob matched against the tag
    name; the list's order is its precedence, so an existing pattern string
    keeps its position when its count is updated. The count is validated with
    the same strict rule as ``target_total`` (F-5: bare ``\\d+``, no sign,
    underscores, or padding — a negative value is a diagnosed refusal, exit
    1), and an empty or whitespace-only pattern is a usage error (2).
    """
    pattern = pattern.strip()
    if not pattern:
        return _rules_usage("a target pattern must not be empty")
    if not _TARGET_TOTAL_RE.match(count):
        if _NEGATIVE_INT_RE.match(count):
            print(
                f"error: target count must not be negative, got {count!r}",
                file=sys.stderr,
            )
            print(
                "fix: pass a non-negative integer (e.g. "
                f"edcph rules target-add {pattern} 50)",
                file=sys.stderr,
            )
            return 1
        return _rules_usage(
            f"target count expects a non-negative integer, got {count!r}"
        )
    value = int(count)
    for override in rules.target_overrides:
        if override["pattern"] == pattern:
            override["count"] = value  # update in place: position is precedence
            return _save_rules_or_refuse(rules, path)
    rules.target_overrides.append({"pattern": pattern, "count": value})
    return _save_rules_or_refuse(rules, path)


def _target_remove(rules, path, pattern: str) -> int:
    """Drop one override, by exact pattern-string match.

    Removal is by the stored pattern string, not by what it would match, so
    two entries that differ only in case are distinct. Surrounding whitespace
    is ignored on both sides (the same tolerance :func:`_target_add` applies
    when it stores a pattern). A pattern that is not stored is a usage error
    naming it (exit 2, message on stderr, empty stdout).
    """
    needle = pattern.strip()
    for index, override in enumerate(rules.target_overrides):
        if override["pattern"] == needle:
            del rules.target_overrides[index]
            return _save_rules_or_refuse(rules, path)
    return _rules_usage(f"no such target pattern: {needle}")


def _rules(args: argparse.Namespace) -> int:
    """The rules handler: read-modify-write the state file behind the CLI.

    The rules file path comes from :func:`edcph.common.config.rules_file_path`
    (the content root's ``phrases/`` folder), so tests pin
    ``EDCPH_CONTENT_ROOT`` to keep the state hermetic. Corrupt state is a
    refusal: :class:`RulesError` becomes a stderr diagnosis and exit 1,
    never a traceback.
    """
    path = config.rules_file_path(os.environ)
    try:
        rules = load_rules(path)
    except RulesError as exc:
        print(f"edcph: {exc}", file=sys.stderr)
        return 1

    command = args.rules_command
    if command == "show":
        print(json.dumps(rules.to_dict()))
        return 0
    if command == "set":
        if args.key not in _SETTABLE_KEYS:
            if args.key == "target_overrides":
                return _rules_usage(
                    "target_overrides is managed by target-add/target-remove/targets"
                )
            return _rules_usage(
                f"unknown key {args.key!r} (expected one of "
                f"{', '.join(_SETTABLE_KEYS)}, target_overrides)"
            )
        return _set_scalar(rules, path, args.key, args.value)
    if command == "target-add":
        return _target_add(rules, path, args.pattern, args.count)
    if command == "target-remove":
        return _target_remove(rules, path, args.pattern)
    if command == "targets":
        # A bare JSON list: the order IS the precedence (first match wins),
        # so the document order is preserved exactly as printed.
        print(json.dumps(rules.target_overrides))
        return 0
    return _rules_usage(
        "a subcommand is required (show, set, "
        "target-add, target-remove, targets)"
    )


def cmd_rules(argv: list[str]) -> int:
    """The rules subcommand from a raw argv list, e.g. ``["rules", "show"]``.

    Parses with the CLI's own parser, so a bad subcommand exits 2 with the
    message on stderr and nothing on stdout. ``argv`` must name the rules
    subcommand; the parsed namespace is handed to :func:`_rules`.
    """
    args = build_parser().parse_args(argv)
    return _rules(args)


# ---------------------------------------------------------------------------
# validate
# ---------------------------------------------------------------------------


def _validate(args: argparse.Namespace) -> int:
    """The validate handler: check a phrases file, print findings to stderr.

    The target is the generated family file (``npc_phrases_path``) by default —
    the file this skill authors — or the live custom file (``custom_file_path``)
    with ``--live``, the file EDCoPilot actually loads. Exit 1 when any
    error-level finding exists, 0 when clean (warnings alone do not fail —
    ruling 7); usage errors exit 2 via argparse. Every read is ``utf-8-sig``
    (F-4 ruling: tolerant everywhere), so a BOM is tolerated, not a finding;
    bytes that are not valid UTF-8 remain an error-level finding. A missing
    target file is a valid empty validation (first run), not a crash.
    """
    env = dict(os.environ)
    findings: list[Finding] = []

    custom = (
        config.custom_file_path(env)
        if getattr(args, "live", False)
        else config.npc_phrases_path(env)
    )
    text: str | None = None
    try:
        text = custom.read_text(encoding="utf-8-sig")
    except OSError:
        text = None  # a missing file is a valid empty validation
    except UnicodeDecodeError as exc:
        findings.append(
            Finding("error", "encoding", f"{custom} is not valid UTF-8: {exc}")
        )

    blocks = parse_custom_file(text) if text is not None else []

    try:
        rules = load_rules(config.rules_file_path(env))
    except RulesError as exc:
        # Nothing may be silently dropped: the accumulated findings (e.g. a
        # BOM error) print before the refusal diagnosis.
        for finding in findings:
            print(f"{finding.level}: {finding.message}", file=sys.stderr)
        print(f"edcph: {exc}", file=sys.stderr)
        return 1

    master_path = config.master_file_path(env)
    master_tokens = master_token_names(master_path)
    # F-3: tokens the master file's content uses without defining are
    # EDCoPilot core built-ins (<Commander> and friends); they resolve.
    master_tokens |= master_builtin_tokens(master_path)
    # Ruling 8: the tag names present in the custom file, from the parse.
    custom_file_tags = {block.tag for block in blocks}
    findings.extend(validate_file(blocks, rules, master_tokens, custom_file_tags))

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
# write and push
# ---------------------------------------------------------------------------


def _read_payload(source: str) -> str | None:
    """The payload text from ``source``: a file path, or ``-`` for stdin.

    Returns None after printing an ``error:``/``fix:`` refusal when the
    source cannot be read or decoded, so the caller exits 1 without a
    traceback. The file read uses ``utf-8-sig`` so a BOM-prefixed payload
    (common from Windows PowerShell) writes symmetrically with the
    custom-file handling; undecodable bytes on either path take the same
    aggregated refusal.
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
    """The write handler: read the payload, write the generated family file.

    Exit 0 on success; 1 on refusal — an invalid payload (aggregated
    ``error:``/``fix:`` lines on stderr), an unreadable/unwritable file, or
    an unwritable content root, never a traceback; 2 on usage error, which
    argparse owns (the required ``--payload`` flag). The generated family
    file is git-tracked, so no backup is made; the writer replaces managed
    blocks in place and appends the absent ones.
    """
    raw = _read_payload(args.payload)
    if raw is None:
        return 1
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as exc:
        print(f"error: the payload is not valid JSON: {exc}", file=sys.stderr)
        print(
            "fix: the payload must be a JSON object with the keys blocks "
            "and provenance",
            file=sys.stderr,
        )
        return 1

    try:
        result = write_family(payload, config.npc_phrases_path(os.environ))
    except PayloadError as exc:
        for error, fix in exc.errors:
            print(f"error: {error}", file=sys.stderr)
            print(f"fix: {fix}", file=sys.stderr)
        return 1
    except (OSError, UnicodeDecodeError) as exc:
        print(
            f"error: cannot write the generated family file: {exc}",
            file=sys.stderr,
        )
        print(
            "fix: check the generated family file and its folder, then "
            "write again",
            file=sys.stderr,
        )
        return 1

    # Refresh the generated/README.md template after the family write. The
    # copy is byte-identical to the shipped asset, so it never perturbs the
    # family file's bytes; the agent commits both as a SKILL.md workflow step.
    try:
        refresh_generated_readme(
            config.content_root(os.environ)
            / config.GENERATED_DIR_NAME
            / "README.md"
        )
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
        f"edcph: wrote {result.blocks_written} block(s), preserved "
        f"{result.preserved_tags} tag(s); file: {result.file_path}"
    )
    return 0


def cmd_write(argv: list[str]) -> int:
    """The write subcommand from a raw argv list.

    e.g. ``["write", "--payload", "payload.json"]`` or
    ``["write", "--payload", "-"]``. Parses with the CLI's own parser, so
    a bad flag exits 2 with the message on stderr and nothing on stdout.
    """
    args = build_parser().parse_args(argv)
    return _write(args)


def _push(args: argparse.Namespace) -> int:
    """The push handler: deploy the generated family file into the live file.

    Exit 0 on success (including the no-op: a missing or empty family file
    deploys 0 blocks and never touches the live file); 1 on refusal — an
    unreadable family file, an unwritable live file or state dir, never a
    traceback. The previous live file is backed up to
    ``<state_dir>/backups/`` before it is overwritten.
    """
    try:
        result = push_family(
            config.npc_phrases_path(os.environ),
            config.custom_file_path(os.environ),
            config.state_dir(os.environ),
        )
    except (OSError, UnicodeDecodeError) as exc:
        print(
            f"error: cannot push the family file into the live custom file: "
            f"{exc}",
            file=sys.stderr,
        )
        print(
            "fix: check the generated family file, the live custom file, and "
            "the state directory, then push again",
            file=sys.stderr,
        )
        return 1

    if result.backup_path is not None:
        print(
            f"edcph: pushed {result.blocks_written} block(s), preserved "
            f"{result.preserved_tags} tag(s); backup: {result.backup_path}"
        )
    else:
        print(
            f"edcph: pushed {result.blocks_written} block(s), preserved "
            f"{result.preserved_tags} tag(s)"
        )
    return 0


def cmd_push(argv: list[str]) -> int:
    """The push subcommand from a raw argv list.

    e.g. ``["push"]``. Parses with the CLI's own parser, so a bad flag
    exits 2 with the message on stderr and nothing on stdout.
    """
    args = build_parser().parse_args(argv)
    return _push(args)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="edcph",
        description="EDCoPilot canned NPC phrase override commands",
        epilog="Exit codes: 0 success, 1 refused/findings, 2 usage error.",
    )
    subparsers = parser.add_subparsers(
        dest="command",
        metavar="<command>",
        help="Available commands; each one's --help documents its flags",
    )

    write_parser = subparsers.add_parser(
        "write",
        help="Write a payload into the generated family file",
    )
    write_parser.add_argument(
        "--payload",
        required=True,
        help="payload JSON file, or - to read the payload from stdin",
    )
    write_parser.set_defaults(func=_write)

    push_parser = subparsers.add_parser(
        "push",
        help="Deploy the generated family file into the live custom file",
    )
    push_parser.set_defaults(func=_push)

    scan_parser = subparsers.add_parser(
        "scan", help="Scan journals for new fixed NPC phrases (JSON on stdout)"
    )
    scan_parser.add_argument(
        "--journal-dir",
        default=None,
        help="journal directory override (same as EDCPH_JOURNAL_DIR)",
    )
    scan_parser.add_argument(
        "--edcopilot-root",
        default=None,
        help="EDCoPilot root override (same as EDCPH_EDCOPILOT_ROOT)",
    )
    scan_parser.set_defaults(func=_scan)

    rules_parser = subparsers.add_parser(
        "rules", help="Show and edit the rules state file"
    )
    rules_parser.set_defaults(func=_rules)
    rules_subs = rules_parser.add_subparsers(
        dest="rules_command", metavar="<subcommand>"
    )
    rules_subs.add_parser("show", help="Print the rules JSON")
    set_parser = rules_subs.add_parser("set", help="Set one rules key")
    set_parser.add_argument("key")
    set_parser.add_argument("value")
    target_add_parser = rules_subs.add_parser(
        "target-add",
        help="Set a tag family's target count (pattern is a case-insensitive glob)",
    )
    target_add_parser.add_argument("pattern")
    target_add_parser.add_argument("count")
    target_remove_parser = rules_subs.add_parser(
        "target-remove", help="Remove one target override by its exact pattern"
    )
    target_remove_parser.add_argument("pattern")
    rules_subs.add_parser(
        "targets", help="List the target overrides (list order is precedence)"
    )

    validate_parser = subparsers.add_parser(
        "validate",
        help="Validate a phrases file (findings on stderr)",
    )
    validate_parser.add_argument(
        "--live",
        action="store_true",
        help="validate the live custom file instead of the generated family file",
    )
    validate_parser.set_defaults(func=_validate)

    doctor_parser = subparsers.add_parser(
        "doctor", help="Check the local environment"
    )
    doctor_parser.set_defaults(func=command_doctor)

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
