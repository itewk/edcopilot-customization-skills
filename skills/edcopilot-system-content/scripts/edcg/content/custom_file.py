"""Content file handling functions for EDCoPilot custom speech extensions.

Everything needed to append validated content to the generated family file: the
block splitter, the provenance marker, the per-block labelling and the git commit.
The scripts never pause for a gate; they do refuse impossible or invalid operations.
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from edcg.common import config as config_module
from edcg.common.layout import (
    CUSTOM_FILE_NAME,
    PROVENANCE_RE,
    _is_provenance_comment_line,
    system_colonization_path,
)
from edcg.repo.gitrepo import GitRepo

COMMIT_PREFIX = "edcg"

__all__ = [
    "CUSTOM_FILE_NAME",
    "PROVENANCE_RE",
    "WriteResult",
    "refresh_generated_readme",
    "write_content",
]

#: The generated/README.md template this skill ships beside its scripts. The
#: copy written into a content root is byte-identical to this asset; the
#: sibling skill ships the same template, so last-writer-wins is harmless.
_ASSET = Path(__file__).resolve().parents[3] / "assets" / "generated-readme.md"

#: The skill release version, rendered in the Authored-By line as
#: ``using edcopilot-system-content@<version>``.
VERSION = "2.0.1"


@dataclass(frozen=True)
class WriteResult:
    """Result of a write_content operation.

    Mirrors the old handler's payload with the gate/pause states removed: a
    write can no longer pause, so there is nothing to ask and no workflow table.
    """

    file_path: Path
    commit_hash: Optional[str]


def _marker_field(value: Optional[str]) -> str:
    """Normalize a provenance field value for its attribution line.

    The two-line unclosed format preserves field values verbatim (the edcph
    convention), so every character survives — commas and non-ASCII included
    — except that each CR and LF becomes a single space (a newline would split
    the line). The result is stripped; a blank/whitespace-only value reads as
    ``unknown`` rather than an empty field, never an invented one.
    """
    if value is None:
        return "unknown"
    cleaned = str(value).replace("\r", " ").replace("\n", " ").strip()
    return cleaned or "unknown"


def _split_content_blocks(content_block: str) -> list[str]:
    """Split authored text into tag blocks, each starting at an @ tag line."""
    blocks: list[str] = []
    current: list[str] = []
    for line in content_block.splitlines():
        if line.strip().startswith("@") and current:
            blocks.append("\n".join(current).strip("\n"))
            current = [line]
            continue
        current.append(line)
    if current:
        block = "\n".join(current).strip("\n")
        if block:
            blocks.append(block)
    return [block for block in blocks if block.strip()]


def _collapse_provenance(text: str) -> str:
    """Keep only the first provenance marker/pair, so a file validates as one block.

    A file with one marker per tag block would otherwise make
    ``validate_content`` start at the LAST marker and miss earlier blocks; the
    rewrite path collapses intermediate markers first. Both shapes are
    handled: the legacy single-line ``<!-- provenance: ... -->`` marker and
    the current two-line pair. A contiguous run of attribution comment lines is
    one marker, so the first pair's Prompted-By and Authored-By lines are both
    kept while every later pair is dropped.
    """
    kept: list[str] = []
    in_first_run = False
    seen_any = False
    for line in text.splitlines():
        if _is_provenance_comment_line(line.strip()):
            if not seen_any:
                seen_any = True
                in_first_run = True
                kept.append(line)
            elif in_first_run:
                # Continuation of the first marker's run (the Authored-By line
                # following the first Prompted-By line).
                kept.append(line)
            else:
                continue
        else:
            in_first_run = False
            kept.append(line)
    return "\n".join(kept)


def _append_co_author_trailer(message: str, co_author: Optional[str]) -> str:
    """Append a Co-authored-by trailer naming the harness and model(s)."""
    if not co_author:
        return message
    trailer = co_author.strip()
    if not trailer:
        return message
    return f"{message}\n\nCo-authored-by: {trailer}"


def refresh_generated_readme(readme_path: Path, *, create: bool = False) -> None:
    """Refresh ``<content_root>/generated/README.md`` from the shipped asset.

    Copies the skill's generated-readme.md template asset byte-for-byte.
    With ``create=True`` the file is written even when absent (``init`` is the
    creator); by default an absent README is left alone, because ``write_content``
    must not leave an untracked file in the content repository — its commit
    stages only the family file. The sibling skill ships the same template, so
    the last writer wins harmlessly and the copy is idempotent: identical bytes
    every time, leaving the family file untouched.
    """
    if not (create or readme_path.exists()):
        return
    readme_path.write_bytes(_ASSET.read_bytes())


def write_content(
    system_name: str,
    content_block: str = "",
    model: Optional[str] = None,
    thinking_level: Optional[str] = None,
    commit_co_author: Optional[str] = None,
) -> WriteResult:
    """Append a validated provenance block to the generated family file with git commit.

    This function writes generated speech extension content to the generated family file
    (System-Colonization.txt), prepending the two-line attribution pair to each tag
    block. If the content root is a git repository, it creates a commit with a
    standardized message. Omit the block to commit edits already staged in the
    content repo.

    Args:
        system_name: Name of the system the content is for (used in commit message).
        content_block: The content block to append (should contain @tag lines and
            phrases). Omit or pass an empty string to commit edits already staged
            in the content repo, for example by rewrite_tag.
        model: Optional model id that generated the content (included in the
            Authored-By line; absent reads ``unknown``).
        thinking_level: Optional generating tier's thinking level (included in the
            Authored-By line after the model's ``#``; absent reads ``unknown``).
        commit_co_author: Optional trailer value naming the harness and model(s)
            that produced the content, e.g.
            "🤖 OpenCode (DeepSeek V4.1 Flash Free) <noreply@opencode.ai>".
            The function prefixes it with "Co-authored-by: ".

    Returns:
        WriteResult with file_path (Path to the generated family file) and commit_hash
        (short hash or None).

    The attribution comment format (two unclosed lines per block):
    <!-- Prompted-By: {commander}
    <!-- Authored-By: 🤖 OpenCode ({model}#{thinking_level}) using edcopilot-system-content@{version}

    Commit message format:
    edcg: content {system}
    """
    config = config_module.get_config()
    custom_file = system_colonization_path(config)

    # Defensive belt-and-braces behind the _payload() reader boundary: a direct
    # caller's CRLF would otherwise be doubled by the writer's own newline
    # translation below (\r\n written as \r\n becomes \r\r\n).
    content_block = (content_block or "").replace("\r\n", "\n")

    block = content_block.strip()
    if not block and not custom_file.exists():
        return WriteResult(file_path=custom_file, commit_hash=None)

    if block:
        # Ensure the file exists
        custom_file.parent.mkdir(parents=True, exist_ok=True)
        if not custom_file.exists():
            custom_file.write_text("", encoding="utf-8", newline="\r\n")

        # Build the two-line attribution pair. It names both ends of the work:
        # who prompted (the content repo's commander name) and who authored
        # (the payload's model + thinking level). An absent value reads
        # "unknown" rather than inventing one; _marker_field flattens newlines.
        version = VERSION
        model_name = _marker_field(model)
        level = _marker_field(thinking_level)
        commander = _marker_field(config.commander_name)
        provenance = (
            f"<!-- Prompted-By: {commander}\n"
            f"<!-- Authored-By: 🤖 OpenCode ({model_name}#{level}) "
            f"using edcopilot-system-content@{version}"
        )

        # Prepare the content to append: the attribution pair before each tag
        # block, so the file reads as labelled blocks rather than one pair over
        # many. Blocks stay separated by exactly one blank line.
        if not content_block.endswith("\n"):
            content_block = content_block + "\n"

        blocks = _split_content_blocks(content_block)
        if blocks:
            content_block = "\n\n".join(f"{provenance}\n{chunk}" for chunk in blocks) + "\n"
        else:
            content_block = f"{provenance}\n{content_block}"

        # Read existing content
        existing_content = custom_file.read_text(encoding="utf-8")

        # Append new content with provenance
        # Add a blank line before provenance if file doesn't end with one
        if existing_content and not existing_content.endswith("\n"):
            existing_content += "\n"
        if existing_content and not existing_content.endswith("\n\n"):
            existing_content += "\n"

        new_content = existing_content + content_block

        # Write with CRLF line endings
        custom_file.write_text(new_content, encoding="utf-8", newline="\r\n")

    # Refresh the generated/README.md template after the family write. The
    # copy is byte-identical to the shipped asset (idempotent), so it never
    # perturbs the family file's bytes; an absent README is left alone here —
    # init creates it, and write_content must not leave an untracked file in
    # the content repository.
    refresh_generated_readme(
        custom_file.parent.parent / "README.md"
    )

    # Git commit if auto_commit and it's a repo
    commit_hash = None
    if config.auto_commit and GitRepo.is_repo(config.content_definitions_root):
        with GitRepo(config.content_definitions_root) as repo:
            # Stage only the file this function wrote, as the path relative to
            # the repository root (the save-definition precedent in
            # repo/dossier.py): derived from the repo's own root rather than
            # assuming the generated file sits at it, so a future GitRepo path
            # change cannot make the staged path drift from the commit.
            repo.add(str(custom_file.resolve().relative_to(repo.path)))
            commit_message = f"{COMMIT_PREFIX}: content {system_name}"
            commit_message = _append_co_author_trailer(commit_message, commit_co_author)
            commit_hash = repo.commit(commit_message)

    return WriteResult(
        file_path=custom_file,
        commit_hash=commit_hash,
    )
