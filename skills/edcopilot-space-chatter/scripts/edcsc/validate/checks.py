"""The space-chatter parser, validation engine and master token inventory.

Pure functions over the generated file's text, stdlib only. The parser turns
the file into :class:`Block` values (each carrying its conversation lines and
line span), records ``<!--`` comment line numbers and reports structural
problems as :class:`Finding` values with the exact codes and messages the CLI
prints. Comment lines are ignored structurally (so one stray comment does not
cascade into structural errors) but they are never allowed:
:func:`validate_content` reports each one as the error ``comment_forbidden``;
a non-comment line whose stripped form is exactly ``REPLACE`` is the error
``replace_forbidden``. The content checks (rules, tokens, turn counts, total,
banned/canon terms, ASCII, duplicates, comments, manifest and theme
distribution) layer on top of the parser findings. The token inventory reads
EDCoPilot's shipped master chatter file read-only and returns its lowercased
``<token>`` names plus a presence flag so callers can degrade to the wiki
token list when the master is missing.

The domain format enforced here (see ``references/format.md``):

- A conversation block is ``[example]`` ... ``[\\example]`` exact (surrounding
  whitespace tolerated). Every line inside is ``[<speaker>] message``.
- Blank lines are ignored everywhere. ``<!--`` comment lines are ignored by
  the structural parser and recorded in ``ParseResult.comment_lines``; the
  validator flags every one of them as ``comment_forbidden`` because
  EDCoPilot rejects comments in Space Chatter files.
- ``REPLACE`` is not valid in Space Chatter files: a line whose stripped form
  is exactly ``REPLACE`` (inside or outside a block) is the error
  ``replace_forbidden`` and is not recorded as a block line. The first line
  of a non-empty file is the first ``[example]`` block.
- Speakers are case-insensitive among :data:`ALLOWED_SPEAKERS`.
- Leading parenthesised tokens are conditions among
  :data:`ALLOWED_CONDITIONS`; parenthetical text later in a message is
  ordinary prose.
- Dialogue tokens are ``<name>`` identifiers resolved against the wiki token
  list and the master file's observed inventory.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from edcsc.state.manifest import Manifest, block_fingerprint
from edcsc.state.rules import Rules, resolve_targets, rules_problems

# The speaker tags allowed inside a conversation block, lowercased.
ALLOWED_SPEAKERS = ("ship1", "ship2", "ship3", "ship4", "stationname")

# EDCoPilot's wiki-documented Space Chatter tokens (lowercased). The full
# resolved inventory is these plus the master file's observed tokens.
WIKI_TOKENS = (
    "cmdrname",
    "cmdraddress",
    "myshipname",
    "fuellevels",
    "starsystem",
    "randomstarsystem",
    "stationname",
    "fcCaptain",
)

# The leading parenthesised conditions EDCoPilot understands.
ALLOWED_CONDITIONS = ("not-station", "not-planet", "not-deep-space")

# The built-in canon meta-terms banned when canon_as_reality is true. Matched
# case-insensitively on word boundaries by the validator; kept here as the
# single source of truth.
CANON_META_TERMS = (
    "Elite Dangerous",
    "game",
    "gamer",
    "gaming",
    "player",
    "players",
    "simulation",
    "simulated",
    "NPC",
    "NPCs",
    "respawn",
    "gameplay",
    "developer",
    "developers",
)

# The block delimiters and the forbidden keyword, exact after strip.
_EXAMPLE_OPEN = "[example]"
_EXAMPLE_CLOSE = "[\\example]"
_REPLACE = "REPLACE"

# Comment lines (any ``<!--`` line), after strip. Structurally ignored so
# validation can report them as ``comment_forbidden`` without cascading.
_COMMENT_PREFIX = "<!--"

# A conversation line inside a block: [<speaker>] message.
_CONVERSATION_LINE_RE = re.compile(r"^\[<([A-Za-z0-9_]+)>\]\s*(.*)$")

# An identifier-like <token> in message text (must start with a letter).
_TOKEN_RE = re.compile(r"<([A-Za-z][A-Za-z0-9_]*)>")

# One leading [<speaker>] tag on a master-file line, stripped before scanning
# for tokens so the speaker name itself is never mistaken for a token.
_LEADING_SPEAKER_RE = re.compile(r"^\[<[^>]*>\]\s*")


@dataclass
class Finding:
    """One validation finding: an error (exit 1) or a warning (exit 0)."""

    level: str  # "error" or "warning"
    code: str
    message: str


@dataclass
class BlockLine:
    """One parsed conversation line inside a block.

    ``speaker`` is lowercased; ``message`` is the text after the speaker tag
    and any leading conditions, stripped; ``conditions`` are the leading
    parenthesised condition names in order; ``tokens`` are the lowercased
    ``<token>`` names found in ``message`` in order; ``raw`` is the full
    stripped line including the speaker tag and conditions.
    """

    line_number: int
    speaker: str
    message: str
    conditions: tuple[str, ...]
    tokens: tuple[str, ...]
    raw: str


@dataclass
class Block:
    """One ``[example]`` ... ``[\\example]`` conversation block.

    ``index`` is 1-based in file order; ``start_line``/``end_line`` are the
    1-based line numbers of the delimiters (EOF for an unclosed block).
    """

    index: int
    start_line: int
    end_line: int
    lines: list[BlockLine]

    @property
    def raw_lines(self) -> list[str]:
        """The block's speaker lines as rendered (stripped raw lines)."""
        return [line.raw for line in self.lines]


@dataclass
class ParseResult:
    """Everything the parser observed in a file's text."""

    blocks: list[Block]
    comment_lines: list[int]
    findings: list[Finding]


def parse_space_chatter(text: str) -> ParseResult:
    """Parse space-chatter file text into blocks, comment lines and findings.

    Lines are ``text.splitlines()`` numbered 1-based. Blank lines are ignored
    everywhere and never produce findings. Comment lines (stripped form starts
    with ``<!--``) are ignored structurally — they never cause structural
    findings — but their 1-based line numbers are recorded in
    ``comment_lines`` so the validator can flag every one as
    ``comment_forbidden``. Structural errors are collected as error
    :class:`Finding` values; parsing continues so every problem is reported
    and blocks still reach the content checks:

    - ``replace_forbidden``: any non-comment line whose stripped form is
      exactly ``REPLACE`` (inside or outside a block); the line is not
      recorded as a block line and produces no other finding.
    - ``example_nested``: a second ``[example]`` while a block is open; the
      nested opener is ignored.
    - ``example_stray``: a ``[\\example]`` with no block open.
    - ``example_unclosed``: EOF with a block still open; the block is still
      appended with ``end_line`` at the last line number.
    - ``outside_block``: any other non-blank, non-comment line outside a
      block (text truncated to 60 chars).
    - ``line_malformed``: an inside-block line that is not
      ``[<speaker>] message``; not recorded as a line.
    - ``speaker_unknown``: a speaker outside :data:`ALLOWED_SPEAKERS`; the
      line is still recorded and counted as a turn.
    - ``condition_unknown``: a leading parenthesised condition not in
      :data:`ALLOWED_CONDITIONS`; the prefix is still stripped to prevent a
      cascade.
    - ``message_empty``: no message text remains after the tag and conditions.
    - ``block_empty``: a closed block with no recorded lines.
    """
    lines = text.splitlines()
    blocks: list[Block] = []
    comment_lines: list[int] = []
    findings: list[Finding] = []

    open_start_line: int | None = None
    open_lines: list[BlockLine] = []

    def add_error(code: str, message: str) -> None:
        findings.append(Finding("error", code, message))

    def close_block(line_number: int) -> None:
        nonlocal open_start_line, open_lines
        assert open_start_line is not None, "close_block requires an open block"
        blocks.append(
            Block(
                index=len(blocks) + 1,
                start_line=open_start_line,
                end_line=line_number,
                lines=open_lines,
            )
        )
        if not open_lines:
            add_error(
                "block_empty",
                f"conversation block opened at line {open_start_line} has no lines",
            )
        open_start_line = None
        open_lines = []

    for index, raw_line in enumerate(lines):
        line_number = index + 1
        stripped = raw_line.strip()
        if not stripped:
            continue
        if stripped.startswith(_COMMENT_PREFIX):
            comment_lines.append(line_number)
            continue

        if stripped == _REPLACE:
            add_error(
                "replace_forbidden",
                f"REPLACE is not valid in Space Chatter files at line "
                f"{line_number} (EDCoPilot has no replace keyword for "
                "Space Chatter); remove the line",
            )
            continue

        if stripped == _EXAMPLE_OPEN:
            if open_start_line is not None:
                add_error(
                    "example_nested",
                    f"nested [example] at line {line_number} "
                    f"(block opened at line {open_start_line})",
                )
            else:
                open_start_line = line_number
                open_lines = []
            continue

        if stripped == _EXAMPLE_CLOSE:
            if open_start_line is None:
                add_error(
                    "example_stray",
                    f"stray [\\example] at line {line_number}",
                )
            else:
                close_block(line_number)
            continue

        if open_start_line is None:
            add_error(
                "outside_block",
                f"unexpected line outside [example] block at line "
                f"{line_number}: {stripped[:60]}",
            )
            continue

        match = _CONVERSATION_LINE_RE.match(stripped)
        if match is None:
            add_error(
                "line_malformed",
                f"malformed conversation line at line {line_number}: "
                "expected [<speaker>] message",
            )
            continue

        raw_speaker = match.group(1)
        speaker = raw_speaker.lower()
        if speaker not in ALLOWED_SPEAKERS:
            add_error(
                "speaker_unknown",
                f"unknown speaker {raw_speaker} at line {line_number} "
                f"(allowed: {', '.join(ALLOWED_SPEAKERS)})",
            )

        remaining = match.group(2).strip()
        conditions: list[str] = []
        while remaining.startswith("(") and ")" in remaining:
            close_index = remaining.index(")")
            inner = remaining[1:close_index]
            if inner in ALLOWED_CONDITIONS:
                conditions.append(inner)
            else:
                add_error(
                    "condition_unknown",
                    f"unknown condition ({inner}) at line {line_number}",
                )
            # Strip the prefix even when the condition is unknown so one typo
            # cannot cascade into more condition findings.
            remaining = remaining[close_index + 1:].strip()

        message = remaining
        if not message:
            add_error(
                "message_empty",
                f"conversation line at line {line_number} has no message text",
            )

        tokens = tuple(m.lower() for m in _TOKEN_RE.findall(message))
        open_lines.append(
            BlockLine(
                line_number=line_number,
                speaker=speaker,
                message=message,
                conditions=tuple(conditions),
                tokens=tokens,
                raw=stripped,
            )
        )

    if open_start_line is not None:
        add_error(
            "example_unclosed",
            f"unclosed [example] opened at line {open_start_line}",
        )
        # Still append the open block so counts and content checks can run.
        blocks.append(
            Block(
                index=len(blocks) + 1,
                start_line=open_start_line,
                end_line=len(lines),
                lines=open_lines,
            )
        )

    return ParseResult(
        blocks=blocks,
        comment_lines=comment_lines,
        findings=findings,
    )


def master_token_inventory(master_path: Path) -> tuple[set[str], bool]:
    """EDCoPilot's master-file token inventory as ``(tokens, present)``.

    Read-only source for tokens beyond the wiki set. A missing, unreadable or
    undecodable master file yields ``(set(), False)``; a readable file yields
    ``(tokens, True)`` even when no tokens appear in it. Comment lines are
    skipped, one leading ``[<speaker>]`` tag is stripped so the speaker name
    is never mistaken for a token, and every observed ``<name>`` token is
    lowercased. The read is ``utf-8-sig`` so a BOM'd master file still scans
    cleanly.
    """
    try:
        text = master_path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError):
        return set(), False

    tokens: set[str] = set()
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith(_COMMENT_PREFIX):
            continue
        line = _LEADING_SPEAKER_RE.sub("", line, count=1)
        tokens.update(match.lower() for match in _TOKEN_RE.findall(line))
    return tokens, True


# ---------------------------------------------------------------------------
# Content validation
# ---------------------------------------------------------------------------


def _is_int(value: object) -> bool:
    """True for a real integer value; booleans are not integers here."""
    return isinstance(value, int) and not isinstance(value, bool)


def _word_pattern(term: str) -> re.Pattern[str]:
    """A case-insensitive whole-word pattern for a banned/meta term."""
    return re.compile(r"(?<!\w)" + re.escape(term) + r"(?!\w)", re.IGNORECASE)


def _check_tokens(
    parse: ParseResult,
    master_tokens: set[str] | frozenset[str],
    master_present: bool,
) -> list[Finding]:
    """Every dialogue token resolves against wiki + master-file inventory.

    A missing master file degrades unknown tokens to warnings and adds one
    ``master_missing`` warning; a present master makes them errors.
    """
    findings: list[Finding] = []
    inventory = {token.lower() for token in WIKI_TOKENS}
    inventory.update(token.lower() for token in master_tokens)
    if not master_present:
        findings.append(
            Finding(
                "warning",
                "master_missing",
                "master file not found; token validation is limited to the "
                "wiki token list",
            )
        )
    for block in parse.blocks:
        for line in block.lines:
            for token in line.tokens:
                if token in inventory:
                    continue
                if master_present:
                    findings.append(
                        Finding(
                            "error",
                            "token_unknown",
                            f"unknown token <{token}> at line "
                            f"{line.line_number} (not a wiki or master-file "
                            "token)",
                        )
                    )
                else:
                    findings.append(
                        Finding(
                            "warning",
                            "token_unknown",
                            f"unknown token <{token}> at line "
                            f"{line.line_number}",
                        )
                    )
    return findings


def _check_turns(parse: ParseResult, rules: Rules) -> list[Finding]:
    """Per-block speaker line counts within ``[min_turns, max_turns]``."""
    min_turns = rules.min_turns
    max_turns = rules.max_turns
    if not (_is_int(min_turns) and min_turns >= 1):
        return []
    if not (_is_int(max_turns) and max_turns >= 1):
        return []
    if min_turns > max_turns:
        return []
    findings: list[Finding] = []
    for block in parse.blocks:
        count = len(block.lines)
        if count < min_turns:
            findings.append(
                Finding(
                    "error",
                    "turns_min",
                    f"conversation {block.index} has {count} line(s), below "
                    f"min_turns {min_turns}",
                )
            )
        elif count > max_turns:
            findings.append(
                Finding(
                    "error",
                    "turns_max",
                    f"conversation {block.index} has {count} line(s), above "
                    f"max_turns {max_turns}",
                )
            )
    return findings


def _check_total(parse: ParseResult, rules: Rules) -> list[Finding]:
    """Block count equals a positive ``total_conversations``."""
    total = rules.total_conversations
    if not _is_int(total) or total <= 0:
        return []
    if len(parse.blocks) == total:
        return []
    return [
        Finding(
            "error",
            "count_total",
            f"file has {len(parse.blocks)} conversation(s), "
            f"rules.total_conversations is {total}",
        )
    ]


def _check_term_bans(parse: ParseResult, rules: Rules) -> list[Finding]:
    """Banned words and (when canon is reality) canon meta-terms in messages."""
    findings: list[Finding] = []
    banned_words = (
        rules.banned_words if isinstance(rules.banned_words, list) else []
    )
    for term in banned_words:
        if not isinstance(term, str) or not term.strip():
            continue
        pattern = _word_pattern(term)
        for block in parse.blocks:
            for line in block.lines:
                if pattern.search(line.message):
                    findings.append(
                        Finding(
                            "error",
                            "banned_word",
                            f'banned word "{term}" at line {line.line_number}',
                        )
                    )
    if rules.canon_as_reality:
        for term in CANON_META_TERMS:
            pattern = _word_pattern(term)
            for block in parse.blocks:
                for line in block.lines:
                    if pattern.search(line.message):
                        findings.append(
                            Finding(
                                "error",
                                "canon_meta",
                                f'canon meta-term "{term}" at line '
                                f"{line.line_number} (canon must be treated "
                                "as reality)",
                            )
                        )
    return findings


def _check_ascii(text: str) -> list[Finding]:
    """Every non-blank, non-comment line is printable ASCII (0x20-0x7E).

    Comment lines are skipped here because :func:`_check_comments` already
    reports them as ``comment_forbidden`` errors (one finding per line, not a
    second ASCII finding for an emoji comment).
    """
    findings: list[Finding] = []
    for index, raw_line in enumerate(text.splitlines()):
        stripped = raw_line.strip()
        if not stripped or stripped.startswith(_COMMENT_PREFIX):
            continue
        for char in raw_line:
            code = ord(char)
            if 0x20 <= code <= 0x7E:
                continue
            findings.append(
                Finding(
                    "error",
                    "ascii",
                    f"non-ASCII or control character U+{code:04X} at line "
                    f"{index + 1}",
                )
            )
            break
    return findings


def _check_duplicates(parse: ParseResult) -> list[Finding]:
    """Exact duplicate conversations (normalised speaker + message) fail."""
    findings: list[Finding] = []
    seen: dict[str, int] = {}
    for block in parse.blocks:
        key = "\n".join(
            f"{line.speaker}|{' '.join(line.message.lower().split())}"
            for line in block.lines
        )
        if key in seen:
            findings.append(
                Finding(
                    "error",
                    "duplicate",
                    f"conversation {block.index} duplicates conversation "
                    f"{seen[key]}",
                )
            )
        else:
            seen[key] = block.index
    return findings


def _check_comments(parse: ParseResult) -> list[Finding]:
    """Every ``<!--`` comment line is forbidden in a Space Chatter file."""
    return [
        Finding(
            "error",
            "comment_forbidden",
            f"comment line at line {line_number} is not allowed in a Space "
            "Chatter file (EDCoPilot rejects comments); remove the comment",
        )
        for line_number in parse.comment_lines
    ]


def _check_manifest(
    parse: ParseResult,
    rules: Rules,
    manifest: Manifest | None,
    live: bool,
) -> list[Finding]:
    """Manifest sync, known themes and per-theme target counts."""
    if manifest is None:
        if live:
            return [
                Finding(
                    "warning",
                    "manifest_missing",
                    "manifest not available; theme distribution not checked",
                )
            ]
        return [
            Finding(
                "error",
                "manifest_missing",
                "manifest is missing; run write to regenerate it",
            )
        ]

    findings: list[Finding] = []
    if len(manifest.blocks) != len(parse.blocks):
        findings.append(
            Finding(
                "error",
                "manifest_blocks",
                f"manifest has {len(manifest.blocks)} block(s), file has "
                f"{len(parse.blocks)} conversation(s)",
            )
        )
    for position in range(min(len(manifest.blocks), len(parse.blocks))):
        entry = manifest.blocks[position]
        block = parse.blocks[position]
        if entry.fingerprint.lower() != block_fingerprint(block.raw_lines):
            findings.append(
                Finding(
                    "error",
                    "manifest_fingerprint",
                    f"manifest is out of sync at conversation "
                    f"{position + 1} (line {block.start_line}); run write or "
                    "rewrite",
                )
            )
    theme_names = {theme.name for theme in rules.themes}
    unknown_themes: list[str] = []
    for entry in manifest.blocks:
        if entry.theme not in theme_names and entry.theme not in unknown_themes:
            unknown_themes.append(entry.theme)
    for name in unknown_themes:
        findings.append(
            Finding(
                "error",
                "manifest_theme",
                f'manifest theme "{name}" is not in the rules themes',
            )
        )
    targets, errors = resolve_targets(rules)
    if not errors:
        for theme in rules.themes:
            count = sum(
                1 for entry in manifest.blocks if entry.theme == theme.name
            )
            target = targets[theme.name]
            if count != target:
                findings.append(
                    Finding(
                        "error",
                        "theme_count",
                        f'theme "{theme.name}" has {count} conversation(s), '
                        f"target is {target}",
                    )
                )
    return findings


def validate_content(
    text: str,
    rules: Rules,
    *,
    master_tokens: set[str] | frozenset[str],
    master_present: bool,
    manifest: Manifest | None,
    live: bool = False,
) -> list[Finding]:
    """Run every content check over ``text``; return the findings.

    Findings come back in a stable order: parser findings (including
    ``replace_forbidden``), rules problems, tokens, turns, total,
    banned/canon terms, ASCII, duplicates, ``comment_forbidden`` errors (in
    both generated and live modes), then manifest/theme checks.
    """
    parse = parse_space_chatter(text)
    findings: list[Finding] = []
    findings.extend(parse.findings)
    for error, _fix in rules_problems(rules):
        findings.append(Finding("error", "rules", f"{error}"))
    findings.extend(_check_tokens(parse, master_tokens, master_present))
    findings.extend(_check_turns(parse, rules))
    findings.extend(_check_total(parse, rules))
    findings.extend(_check_term_bans(parse, rules))
    findings.extend(_check_ascii(text))
    findings.extend(_check_duplicates(parse))
    findings.extend(_check_comments(parse))
    findings.extend(_check_manifest(parse, rules, manifest, live))
    return findings
