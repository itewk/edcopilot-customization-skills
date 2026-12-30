import os
from edcshared.fileio import (
    atomic_write_bytes, backup_bytes, dominant_newline, existing_file_text,
    normalize_provenance, provenance_field, refresh_readme, utc_stamp,
)

def test_dominant_newline_rules():
    assert dominant_newline(None) == os.linesep
    assert dominant_newline("no newline") == os.linesep
    assert dominant_newline("a\r\nb\r\nc\n") == "\r\n"
    assert dominant_newline("a\nb\nc\r\n") == "\n"

def test_existing_file_text_strips_one_bom_and_missing_is_none(tmp_path):
    path = tmp_path / "f.txt"
    path.write_bytes(b"\xef\xbb\xbfhi")
    assert existing_file_text(path) == "hi"
    assert existing_file_text(tmp_path / "missing") is None

def test_atomic_write_bytes_writes_and_leaves_no_temp(tmp_path):
    target = tmp_path / "sub" / "out.txt"
    atomic_write_bytes(target, b"data")
    assert target.read_bytes() == b"data"
    assert sorted(p.name for p in (tmp_path / "sub").iterdir()) == ["out.txt"]

def test_backup_bytes_stamp_and_collision_suffix(tmp_path):
    first = backup_bytes(b"one", tmp_path, base_name="X", stamp="20260101T000000")
    second = backup_bytes(b"two", tmp_path, base_name="X", stamp="20260101T000000")
    assert first.name == "X.20260101T000000.txt" and first.read_bytes() == b"one"
    assert second.name == "X.20260101T000000-1.txt" and second.read_bytes() == b"two"

def test_refresh_readme_plain_and_atomic(tmp_path):
    template = tmp_path / "tpl.md"
    template.write_bytes(b"# tpl\n")
    plain = tmp_path / "plain" / "README.md"
    refresh_readme(plain, template)
    assert plain.read_bytes() == b"# tpl\n"
    atomic = tmp_path / "atomic" / "README.md"
    refresh_readme(atomic, template, atomic=True)
    assert atomic.read_bytes() == b"# tpl\n"

def test_provenance_helpers():
    assert provenance_field(None) == "unknown"
    assert normalize_provenance({"model": "m"}, "CMDR") == {
        "prompted_by": "CMDR", "model": "m", "thinking_level": "unknown",
    }

def test_utc_stamp_shape():
    stamp = utc_stamp()
    assert len(stamp) == 15 and stamp[8] == "T" and stamp.isalnum()
