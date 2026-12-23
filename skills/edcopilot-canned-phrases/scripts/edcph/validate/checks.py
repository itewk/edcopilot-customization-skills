"""The custom-file validator: structure, counts, ASCII, tokens.

Pure functions over parsed blocks and rules, stdlib only. The CLI layer
(:func:`edcph.cli.cmd_validate`) reads the custom file's bytes (so a BOM can
be detected — Review Focus #3), decodes UTF-8, parses the text into
:class:`Block` values, and hands them here; the findings come back as
:class:`Finding` values for the CLI to print.

The checks (per the plan):

- **structure**: tag names match ``[A-Za-z0-9_]+``; every ``@Associate:<tag>=``
  key has a matching ``@<tag>`` block (an orphaned run parses as a Block with
  empty lines, which this check flags); a ``REPLACE`` line only appears as the
  first line of a block. The check is scoped intrinsically (1.2.0), like counts
  and ascii: a block is in scope iff it carries at least one ``@Associate:``
  line. Foreign sibling-skill blocks carry none, so their shape is not this
  skill's to flag.
- **counts**: each tracked block's phrase-line count (excluding comments,
  ``@Associate``/``@tag`` headers, ``REPLACE``, blanks) reaches the count in
  force for its tag — the first ``rules.target_overrides`` pattern that globs
  the tag name, else ``rules.target_total`` (see
  :meth:`edcph.state.rules.Rules.effective_target`, the single source of
  truth); when there is nothing to count against (``target_total`` is None
  AND ``target_overrides`` is empty), ONE warning — not per-block spam
  (Review Focus #5). The check is scoped intrinsically (1.2.0): a block is
  in scope iff it carries at least one ``@Associate:`` line. Foreign
  sibling-skill blocks carry none, so they are not this skill's to count.
- **ascii**: tracked-block phrase lines are ASCII (error); preserved and
  untracked content never reaches a :class:`Block`, so it is not checked.
  Like counts, the check is scoped intrinsically: only blocks carrying
  ``@Associate:`` lines are checked.
- **token resolution**: every ``<token>`` in a managed line resolves to a
  master-file token, a custom-file tag, or one of EDCoPilot's wiki-documented
  global tokens (:data:`WIKI_GLOBAL_TOKENS`) (flat resolution). Tokens the
  master file's content uses without defining are EDCoPilot core built-ins
  (:func:`master_builtin_tokens`) and resolve. When the master inventory is
  empty (master file missing), unresolvable tokens degrade to warnings — the
  validator cannot distinguish "unresolvable" from "no inventory to check
  against" (Review Focus #6). The check is scoped intrinsically (1.2.0), like
  counts and ascii: a block is in scope iff it carries at least one
  ``@Associate:`` line. Foreign sibling-skill blocks carry none, so their
  tokens are not this skill's to resolve.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from edcph.state.rules import Rules

# The custom-file association line: @Associate:<tag>=<key>.
_ASSOCIATE_PREFIX = "@Associate:"

# A tag name is alphanumeric plus underscore (the structure check pins this).
_TAG_NAME = re.compile(r"[A-Za-z0-9_]+\Z")

# A <token> reference in a phrase line: an identifier-like name.
_TOKEN = re.compile(r"<([A-Za-z0-9_]+)>")

# The EDCoPilot REPLACE keyword: a block's first content line.
_REPLACE = "REPLACE"

# An HTML-style comment line (the provenance marker and friends).
_COMMENT_PREFIX = "<!--"

# EDCoPilot's documented global tokens, verbatim from the wiki
# (https://razzserver.com/dokuwiki/doku.php?id=speech_extensions_tokens,
# retrieved 2026-12-23). The master file's own content-line usage derives most
# of these as built-ins, but the master file never uses <mycallsign> or
# <shipCorporation>, so that derivation cannot see them — yet EDCoPilot core
# resolves them at speak time regardless. Keeping the documented list here means
# the validator recognises every wiki-global token without requiring the master
# file to define it. Casing matters: the tokens are matched exactly as documented.
WIKI_GLOBAL_TOKENS = frozenset({
    "Commander",
    "Nice",
    "cmdrname",
    "cmdraddress",
    "myshipname",
    "fuellevels",
    "starsystem",
    "randomstarsystem",
    "stationname",
    "fcCaptain",
    "shipAIName",
    "mycallsign",
    "callsign",
    "othercallsign",
    "flightnum",
    "shipCorporation",
    "shipCorpShipType",
    "localdestination",
})


def _strip_inline_comment(line: str) -> str:
    """The ``line`` up to its first ``<!--``, stripped of trailing space.

    Real master-file header lines carry inline comments
    (``@hungry <!-- a note -->``); the tag name lives before the comment, so
    the comment must not pollute the extracted name (F-2).
    """
    return line.split(_COMMENT_PREFIX, 1)[0].strip()


@dataclass
class Block:
    """One managed block of the custom file.

    ``tag`` is the raw tag name as it appears after the ``@`` (kept verbatim
    so the structure check can flag invalid names); ``associate_keys`` are the
    ``@Associate:<tag>=<key>`` values mapped to the tag; ``lines`` are the
    block's phrase lines (comments, blanks, and a first-line ``REPLACE`` are
    excluded by :func:`parse_custom_file`; a misplaced ``REPLACE`` stays in
    ``lines`` so the structure check can flag it); ``has_replace`` records
    whether the block's first content line was ``REPLACE``.
    """

    tag: str
    associate_keys: list[str] = field(default_factory=list)
    lines: list[str] = field(default_factory=list)
    has_replace: bool = False


@dataclass
class Finding:
    """One validation finding: an error (exit 1) or a warning (exit 0)."""

    level: str  # "error" or "warning"
    code: str
    message: str


def parse_custom_file(text: str) -> list[Block]:
    """Split custom-file text into managed blocks.

    A managed block is an ``@<tag>`` header line and its phrase lines; the run
    of ``@Associate:<tag>=<key>`` lines immediately before a header supplies
    that block's :attr:`Block.associate_keys` (ruling 5: several keys for one
    tag are one block). An ``@Associate`` run with no matching header yields a
    Block with empty lines — the structure check flags it as a missing block.

    Comment lines (``<!-- ... -->``), blank lines, and a first-content-line
    ``REPLACE`` are not phrase lines; a ``REPLACE`` line anywhere else is kept
    in :attr:`Block.lines` so the structure check can flag its placement. Lines
    before the first header are preserved content, not managed, and are not
    returned.
    """
    blocks: list[Block] = []
    pending: dict[str, list[str]] = {}  # tag -> associate keys, in file order
    current: Block | None = None
    first_content = True  # the next content line is this block's first

    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith(_COMMENT_PREFIX):
            continue
        if line.startswith(_ASSOCIATE_PREFIX):
            # F-2: an inline <!-- comment must not ride along with the tag or key.
            rest = _strip_inline_comment(line)[len(_ASSOCIATE_PREFIX):]
            tag, separator, key = rest.partition("=")
            if not separator:
                continue  # no '=' carries no key (mirrors coverage.associate_keys)
            pending.setdefault(tag.strip(), []).append(key.strip())
            continue
        if line.startswith("@"):
            # F-2: strip an inline comment before extracting the tag name; a
            # header whose tag becomes empty is skipped, mirroring
            # master_token_names' `if tag:` guard.
            tag = _strip_inline_comment(line)[1:].strip()
            if not tag:
                continue
            current = Block(tag=tag, associate_keys=pending.pop(tag, []))
            blocks.append(current)
            first_content = True
            continue
        # A content line: belongs to the current block, or is preserved
        # content before the first header (never managed).
        if current is None:
            continue
        if first_content:
            first_content = False
            if line == _REPLACE:
                current.has_replace = True
                continue
        current.lines.append(line)

    # Associate runs whose tag never got a header are orphaned: surface them
    # as empty-line Blocks so the structure check can flag them.
    for tag, keys in pending.items():
        blocks.append(Block(tag=tag, associate_keys=keys))
    return blocks


def master_token_names(master_file: Path) -> set[str]:
    """The tag names defined in EDCoPilot's master speech-extensions file.

    Read-only inventory source; an empty set when the file is missing (Review
    Focus #6) — the validator degrades gracefully rather than guessing. Only
    ``@<tag>`` header lines define tokens; ``@Associate:`` lines are mappings,
    not definitions, and are skipped.

    The read is ``utf-8-sig`` so a BOM'd master file still yields its first
    tag (a BOM is not whitespace, and ``"\\ufeff@hungry"`` fails
    ``startswith("@")``); invalid UTF-8 degrades to the same empty inventory
    as a missing file (ruling 4), never a traceback. Inline ``<!--`` comments
    on header lines are stripped before the tag name is extracted (F-2): the
    real master file has hundreds of them, and leaving them in would pollute
    the inventory with ``hungry <!-- ...`` pseudo-names.
    """
    names: set[str] = set()
    try:
        text = master_file.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError):
        return names
    for raw in text.splitlines():
        line = _strip_inline_comment(raw.strip())
        if not line.startswith("@") or line.startswith(_ASSOCIATE_PREFIX):
            continue
        tag = line[1:].strip()
        if tag:
            names.add(tag)
    return names


def master_builtin_tokens(master_file: Path) -> set[str]:
    """EDCoPilot core built-in tokens the master file uses but never defines.

    The master file's content lines reference tokens that no ``@`` header
    defines — ``<Commander>``, ``<flightnum>``, and friends (F-3): EDCoPilot
    core resolves those itself, so they are built-ins, and the validator must
    not flag custom content that reuses them. A token the master content uses
    AND defines as a master tag is not a built-in (the definition wins); the
    built-in set is exactly "referenced in master content lines (after inline
    comments are stripped) minus defined master tags". Empty set when the file
    is missing or undecodable — the same graceful degradation as
    :func:`master_token_names`.
    """
    referenced: set[str] = set()
    defined: set[str] = set()
    try:
        text = master_file.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError):
        return set()
    for raw in text.splitlines():
        line = _strip_inline_comment(raw.strip())
        if not line:
            continue
        if line.startswith("@"):
            if line.startswith(_ASSOCIATE_PREFIX):
                continue  # a mapping, not a definition or a content line
            tag = line[1:].strip()
            if tag:
                defined.add(tag)
        else:
            referenced.update(_TOKEN.findall(line))
    return referenced - defined


def validate_file(
    blocks: list[Block],
    rules: Rules,
    master_tokens: set[str],
    custom_file_tags: set[str],
) -> list[Finding]:
    """Run every check over the parsed custom file; return the findings.

    ``master_tokens`` is the master file's tag inventory (empty when the file
    is missing); ``custom_file_tags`` is the set of tag names present in the
    custom file (ruling 8).
    """
    findings: list[Finding] = []
    findings.extend(_check_structure(blocks))
    findings.extend(_check_counts(blocks, rules))
    findings.extend(_check_ascii(blocks, rules))
    findings.extend(_check_tokens(blocks, master_tokens, custom_file_tags))
    return findings


def _check_structure(blocks: list[Block]) -> list[Finding]:
    """Tag names, orphaned associate runs, and REPLACE placement.

    Intrinsic scoping (1.2.0): like counts and ascii, a block is checked only
    when it carries ≥1 ``@Associate:`` line — foreign sibling-skill blocks in
    the shared custom file carry none, so their tag names and REPLACE
    placement are not this skill's findings. The orphaned-run check already
    requires non-empty associate_keys, so it stays intrinsically scoped.
    """
    findings: list[Finding] = []
    for block in blocks:
        if not block.associate_keys:
            continue  # intrinsically scoped: only managed blocks are in scope
        if not _TAG_NAME.fullmatch(block.tag):
            findings.append(
                Finding(
                    "error",
                    "structure",
                    f"tag name {block.tag!r} does not match [A-Za-z0-9_]+",
                )
            )
        if block.associate_keys and not block.lines:
            findings.append(
                Finding(
                    "error",
                    "structure",
                    f"tag {block.tag!r} has @Associate keys but no block content",
                )
            )
        if any(line == _REPLACE for line in block.lines):
            findings.append(
                Finding(
                    "error",
                    "structure",
                    f"tag {block.tag!r}: a REPLACE line is not the first line "
                    "of its block",
                )
            )
    return findings


def _check_counts(blocks: list[Block], rules: Rules) -> list[Finding]:
    """Per-block phrase-line counts against the tag's EFFECTIVE target.

    Review Focus #5: when there is nothing to count against — ``target_total``
    is None AND ``target_overrides`` is empty — ONE warning, not an error and
    not per-block spam. Otherwise each tracked block's phrase-line count
    (excluding ``REPLACE`` lines) must reach the count in force for its tag,
    resolved by :meth:`edcph.state.rules.Rules.effective_target`: the first
    ``target_overrides`` pattern that globs the tag name, else ``target_total``,
    else nothing to check. A file that uses no overrides therefore behaves
    exactly as it did before the key existed.

    Intrinsic scoping (1.2.0): a block is in scope iff it carries ≥1
    ``@Associate:`` line — foreign sibling-skill blocks in the shared custom
    file carry none, so they are not this skill's to count. Bare ``@tag``
    headers without association lines (the shape pool blocks had) are
    therefore out of scope by the same intrinsic rule.
    """
    if rules.target_total is None and not rules.target_overrides:
        return [
            Finding(
                "warning",
                "counts",
                "target_total is not set; per-block phrase counts are not checked",
            )
        ]
    findings: list[Finding] = []
    for block in blocks:
        if not block.associate_keys:
            continue
        count = sum(1 for line in block.lines if line != _REPLACE)
        effective = rules.effective_target(block.tag)
        if effective is None:
            continue  # no default and no matching override: nothing to check
        if count < effective:
            pattern = rules.matched_override(block.tag)
            if pattern is None:
                detail = f"target_total is {effective}"
            else:
                detail = (
                    f"target is {effective} (matched pattern {pattern!r} from "
                    f"target_overrides)"
                )
            findings.append(
                Finding(
                    "error",
                    "counts",
                    f"tag {block.tag!r} has {count} phrase lines, {detail}",
                )
            )
    return findings


def _check_ascii(blocks: list[Block], rules: Rules) -> list[Finding]:
    """Tracked-block phrase lines must be ASCII; foreign content is not seen.

    Intrinsic scoping (1.2.0): only blocks carrying ≥1 ``@Associate:`` line
    are checked — sibling-skill content in the shared custom file is
    preserved verbatim and never rewritten, and it carries no association
    lines, so its encoding is not this skill's finding.
    """
    findings: list[Finding] = []
    for block in blocks:
        if not block.associate_keys:
            continue
        for line in block.lines:
            if not line.isascii():
                findings.append(
                    Finding(
                        "error",
                        "ascii",
                        f"tag {block.tag!r}: managed phrase line is not ASCII: "
                        f"{line!r}",
                    )
                )
    return findings


def _check_tokens(
    blocks: list[Block],
    master_tokens: set[str],
    custom_file_tags: set[str],
) -> list[Finding]:
    """Every ``<token>`` in a managed line must resolve (Review Focus #4).

    Token resolution is flat: a token resolves to a master-file tag, a
    custom-file tag, or one of EDCoPilot's wiki-documented global tokens
    (:data:`WIKI_GLOBAL_TOKENS`). (The old pool-member expansion existed only
    for the descoped custom-token variety mechanism and is gone with it.) When
    the master inventory is empty (master file missing), unresolvable tokens
    degrade to warnings — the validator cannot tell "unresolvable" from "no
    inventory" (Review Focus #6).

    Intrinsic scoping (1.2.0): like counts and ascii, only blocks carrying ≥1
    ``@Associate:`` line are token-checked — foreign sibling-skill content in
    the shared custom file carries none, so its tokens are not this skill's
    findings.
    """
    findings: list[Finding] = []
    level = "warning" if not master_tokens else "error"

    for block in blocks:
        if not block.associate_keys:
            continue  # intrinsically scoped: only managed blocks are in scope
        for line in block.lines:
            for token in _TOKEN.findall(line):
                if (token not in master_tokens
                        and token not in custom_file_tags
                        and token not in WIKI_GLOBAL_TOKENS):
                    findings.append(
                        Finding(
                            level,
                            "tokens",
                            f"token <{token}> does not resolve to a master-file "
                            "token, a custom-file tag, or an EDCoPilot "
                            "wiki-global token",
                        )
                    )
    return findings
