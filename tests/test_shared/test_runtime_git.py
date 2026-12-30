import pytest
from edcshared.runtime_git import PushError, dirty_entries, is_git_repo, validate_co_author

def test_is_git_repo_requires_dot_git_in_the_folder(tmp_path):
    assert is_git_repo(tmp_path) is False
    (tmp_path / ".git").write_text("gitdir: elsewhere\n", encoding="utf-8")
    assert is_git_repo(tmp_path) is True

def test_validate_co_author_names_the_tool_and_rejects_multiline(tmp_path):
    with pytest.raises(PushError) as excinfo:
        validate_co_author("  ", tmp_path, tool="edcpe.py")
    assert "edcpe.py push --co-author" in excinfo.value.fix
    with pytest.raises(PushError):
        validate_co_author("a\nb", tmp_path, tool="edcpe.py")
    assert validate_co_author("  🤖 OpenCode (m) <e>  ", tmp_path, tool="edcpe.py") == "🤖 OpenCode (m) <e>"

def test_dirty_entries_outside_a_repo_raises_push_error(tmp_path):
    with pytest.raises(PushError) as excinfo:
        dirty_entries(tmp_path)
    assert "cannot read the git status" in excinfo.value.error
