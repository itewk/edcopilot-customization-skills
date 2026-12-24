"""Tests for reading and rewriting a system's authored content.

Ported from the old `tests/test_tool_rewrite_content.py`: the calls are sync and
the config is supplied through the environment (the content layer resolves
roots lazily per call). No gate/pause case existed in the old suite.
"""

from pathlib import Path

import pytest

from edcg.content.rewrite import get_system_content, rewrite_tag
from support import run_git as _git

SYSTEM = "Test System"
TAG = f"@StationChatter<~>{SYSTEM}<~>Test Station (ii-42)"
FACT_TAG = f"@StationFact<~>{SYSTEM}<~>Test Station (ii-42)"

CONTENT = f"""<!-- provenance: tool=test model=test -->
{TAG}
UPDATEDB
(allbusiness)Old line one.
(allbusiness)Old line two.
(allbusiness)Old line three.
Unfiltered line four.
Extra line five.
Extra line six.
Extra line seven.


@SystemGreeting<~>{SYSTEM}
UPDATEDB
(allbusiness)Greeting one.
Greeting two.
Greeting three.
"""


@pytest.fixture
def workspace(tmp_path: Path, monkeypatch, git_repo):
    content_root = git_repo(name="content", files={"README.md": "x"})
    (content_root / "context" / "systems").mkdir(parents=True)
    runtime = git_repo(
        name="EDCoPilot/User custom files", files={"README.md": "x"}
    )

    # v2: the authored source of truth is the generated family file inside the
    # content repo; the live custom file is deployment state (push's business).
    custom = (
        content_root
        / "generated"
        / "EdCoPilot.SpeechExtensions.Custom"
        / "System-Colonization.txt"
    )
    custom.parent.mkdir(parents=True)
    custom.write_text(CONTENT, encoding="utf-8", newline="\r\n")

    monkeypatch.setenv("EDCG_CONTENT_DEFINITIONS_ROOT", str(content_root))
    monkeypatch.setenv("EDCG_EDCOPILOT_ROOT", str(runtime.parent))
    monkeypatch.setenv("EDCG_AUTO_COMMIT", "true")
    return {"runtime": runtime, "custom": custom, "content": content_root}


def test_get_system_content_reports_lines_and_bounds(workspace):
    data = get_system_content(SYSTEM)

    tags = {entry["tag"]: entry for entry in data["tags"]}
    assert TAG in tags
    entry = tags[TAG]
    assert entry["count"] == 7
    assert entry["min"] == 6 and entry["max"] == 12
    assert entry["occurrences"] == 1
    assert "(allbusiness)Old line one." in entry["lines"]


def test_get_system_content_counts_fact_paragraphs_not_the_title(workspace):
    workspace["custom"].write_text(
        f"<!-- provenance: tool=test model=test -->\n"
        f"{FACT_TAG}\n"
        "img_url=https://example.invalid/logo.jpg\n"
        "Test Station\n"
        "One paragraph.\n"
        "Two paragraphs.\n",
        encoding="utf-8",
        newline="\r\n",
    )

    data = get_system_content(SYSTEM)

    entry = {e["tag"]: e for e in data["tags"]}[FACT_TAG]
    assert entry["count"] == 2
    assert entry["min"] == 1
    assert entry["max"] == 3


def test_rewrite_removes_lines_and_stages_without_commit(workspace):
    """The rewrite writes the generated file but leaves the commit to write_content."""
    before = _git(workspace["runtime"], "rev-parse", "HEAD")

    result = rewrite_tag(
        SYSTEM, TAG, remove=["(allbusiness)Old line two."],
    )

    assert result["removed"] == 1
    assert result["commit_hash"] is None
    assert _git(workspace["runtime"], "rev-parse", "HEAD") == before
    text = workspace["custom"].read_text(encoding="utf-8")
    assert "(allbusiness)Old line two." not in text
    # v2: the rewrite edits the generated family file in the content repo; the
    # runtime repository is deployment state and gains nothing here.
    assert "generated/EdCoPilot.SpeechExtensions.Custom/System-Colonization.txt" in (
        _git(workspace["content"], "status", "--porcelain", "-uall")
    )


def test_rewrite_takes_no_commit_co_author():
    """The rewrite no longer owns a commit, so it no longer takes attribution."""
    import inspect

    parameters = inspect.signature(rewrite_tag).parameters
    assert "commit_co_author" not in parameters


def test_rewrite_refuses_a_bad_validating_edit(workspace):
    """Dropping below the minimum is refused; the file is untouched."""
    before = workspace["custom"].read_text(encoding="utf-8")

    with pytest.raises(ValueError, match="failed validation"):
        rewrite_tag(
            SYSTEM,
            TAG,
            remove=[
                "(allbusiness)Old line one.",
                "(allbusiness)Old line two.",
                "(allbusiness)Old line three.",
            ],
        )

    assert workspace["custom"].read_text(encoding="utf-8") == before


def test_rewrite_validates_a_pair_shaped_multi_block_file(workspace):
    """Pin (c): collapse keeps only the first pair so rewrite validation sees every block.

    Without pair-aware collapsing, ``validate_content`` would start at the last
    Authored-By line (the second block's pair) and miss an error introduced in
    the first block.
    """
    from edcg.content.custom_file import _collapse_provenance

    pair = (
        "<!-- Prompted-By: CMDR Test\n"
        "<!-- Authored-By: 🤖 OpenCode (test-model#medium) "
        "using edcopilot-system-content@2.0.0\n"
    )
    text = (
        f"{pair}{TAG}\n"
        "UPDATEDB\n"
        "(allbusiness)Old line one.\n"
        "(allbusiness)Old line two.\n"
        "(allbusiness)Old line three.\n"
        "(allbusiness)Old line four.\n"
        "(allbusiness)Old line five.\n"
        "(allbusiness)Old line six.\n"
        "Unfiltered line seven.\n"
        "\n"
        f"{pair}@SystemGreeting<~>{SYSTEM}\n"
        "UPDATEDB\n"
        "(allbusiness)Greeting one.\n"
        "Greeting two.\n"
        "Greeting three.\n"
    )
    collapsed = _collapse_provenance(text)
    assert collapsed.count("<!-- Prompted-By:") == 1
    assert collapsed.count("<!-- Authored-By:") == 1
    assert tail_marker_removed(collapsed)

    workspace["custom"].write_text(text, encoding="utf-8", newline="\r\n")

    # Dropping below the minimum in the FIRST block must be refused: validation
    # covers the whole collapsed file, not just the last block.
    with pytest.raises(ValueError, match="failed validation"):
        rewrite_tag(
            SYSTEM,
            TAG,
            remove=[
                "(allbusiness)Old line one.",
                "(allbusiness)Old line two.",
                "(allbusiness)Old line three.",
            ],
        )
    assert workspace["custom"].read_text(encoding="utf-8") == text


def tail_marker_removed(collapsed: str) -> bool:
    """The second pair is gone (only the first Prompted-By/Authored-By remain)."""
    lines = collapsed.splitlines()
    prompt_indices = [
        index for index, line in enumerate(lines)
        if line.startswith("<!-- Prompted-By:")
    ]
    return prompt_indices == [0]


def test_rewrite_adds_within_bounds(workspace):
    """Adding one line keeps a 6-line tag inside its 6-12 bound."""
    result = rewrite_tag(
        SYSTEM, TAG, add=["(allbusiness)Brand new line."],
    )

    assert result["added"] == 1
    text = workspace["custom"].read_text(encoding="utf-8")
    assert text.count("(allbusiness)Brand new line.") == 1


def test_edit_lands_despite_preexisting_errors(workspace):
    """Pre-existing errors do not block an edit; only introduced errors do."""
    workspace["custom"].write_text(
        f"<!-- provenance: tool=test model=test -->\n"
        f"{TAG}\n"
        "UPDATEDB\n"
        "(allbusiness)Old line one.\n"
        "(allbusiness)Old line two.\n"
        "(allbusiness)Old line three.\n"
        "Unfiltered line four.\n"
        "Extra line five.\n"
        "Extra line six.\n"
        "Extra line seven.\n"
        "\n"
        f"{FACT_TAG}\n"
        "Test Station\n"
        "One paragraph.\n",
        encoding="utf-8",
        newline="\r\n",
    )

    # The StationFact above has no img_url line: a pre-existing error.
    result = rewrite_tag(
        SYSTEM, TAG, remove=["(allbusiness)Old line two."],
    )

    assert result["removed"] == 1
    text = workspace["custom"].read_text(encoding="utf-8")
    assert "(allbusiness)Old line two." not in text

    # An edit that introduces an error is still refused, and writes nothing.
    with pytest.raises(ValueError, match="failed validation"):
        rewrite_tag(
            SYSTEM,
            TAG,
            remove=[
                "(allbusiness)Old line one.",
                "(allbusiness)Old line three.",
                "Unfiltered line four.",
            ],
        )
    assert workspace["custom"].read_text(encoding="utf-8") == text


def test_get_system_content_without_a_root_returns_an_empty_payload(
    tmp_path, monkeypatch
):
    """No resolvable EDCoPilot root is the old empty answer for this read."""
    content_root = tmp_path / "content"
    (content_root / "systems").mkdir(parents=True)
    monkeypatch.setenv("EDCG_CONTENT_DEFINITIONS_ROOT", str(content_root))
    monkeypatch.delenv("EDCG_EDCOPILOT_ROOT", raising=False)

    assert get_system_content(SYSTEM) == {"system_name": SYSTEM, "tags": []}


def test_rewrite_tag_without_a_root_raises_the_resolver_error(
    tmp_path, monkeypatch
):
    """A rewrite needs the generated family file; without it the error is hard."""
    content_root = tmp_path / "content"
    (content_root / "context" / "systems").mkdir(parents=True)
    monkeypatch.setenv("EDCG_CONTENT_DEFINITIONS_ROOT", str(content_root))
    monkeypatch.delenv("EDCG_EDCOPILOT_ROOT", raising=False)

    with pytest.raises(FileNotFoundError, match="content file not found"):
        rewrite_tag(SYSTEM, TAG, remove=["(allbusiness)Old line one."])


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
