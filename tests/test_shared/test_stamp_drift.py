import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
CANONICAL = REPO_ROOT / "shared" / "edcshared"
PARTICIPANTS = (
    "edcopilot-canned-phrases",
    "edcopilot-copilot-events",
    "edcopilot-fleet-carrier-chatter",
    "edcopilot-space-station-chatter",
)

def _files(root: Path) -> dict[str, bytes]:
    return {
        path.relative_to(root).as_posix(): path.read_bytes()
        for path in sorted(root.rglob("*"))
        if path.is_file() and "__pycache__" not in path.parts and path.suffix != ".pyc"
    }

def test_canonical_shared_package_exists():
    assert CANONICAL.is_dir()
    assert _files(CANONICAL)

def test_every_stamped_copy_matches_canonical_bytes():
    canonical = _files(CANONICAL)
    for skill in PARTICIPANTS:
        stamped = REPO_ROOT / "skills" / skill / "scripts" / "edcshared"
        assert stamped.is_dir(), stamped
        assert _files(stamped) == canonical, skill

def test_shared_sources_have_no_asset_paths_or_parent_counting():
    for name, data in _files(CANONICAL).items():
        if name.endswith(".py"):
            text = data.decode("utf-8")
            assert "assets" not in text, name
            assert "parents[" not in text, name

def test_stamp_check_mode_passes_on_the_repo():
    result = subprocess.run(
        [sys.executable, str(REPO_ROOT / "tools" / "stamp_shared.py"), "--check"],
        cwd=REPO_ROOT, capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
