"""Tests for scripts/bump_netbird_pin.py, which raises the NetBird pin."""

import shutil
from pathlib import Path

from scripts.bump_netbird_pin import NOTHING_TO_DO, main, pinned_release

REPO = Path(__file__).resolve().parent.parent
NEW = "9.9.9"
CHECKSUMS = (
    f"{'a' * 64}  netbird_{NEW}_darwin_arm64.tar.gz\n"
    f"{'b' * 64}  netbird_{NEW}_linux_amd64.tar.gz\n"
    f"{'c' * 64}  netbird_{NEW}_linux_arm64.tar.gz\n"
)


def _checkout(tmp_path, checksums=CHECKSUMS):
    (tmp_path / "install").mkdir()
    for name in ("netbird.sha256", "README.md"):
        shutil.copy(REPO / "install" / name, tmp_path / "install" / name)
    (tmp_path / "checksums.txt").write_text(checksums)
    return tmp_path


def _run(root, tag=f"v{NEW}"):
    return main([tag, str(root / "checksums.txt"), "--root", str(root)])


def test_a_newer_release_replaces_the_pin_and_keeps_the_comments(tmp_path):
    root = _checkout(tmp_path)
    before = (root / "install" / "netbird.sha256").read_text()

    assert _run(root) == 0

    after = (root / "install" / "netbird.sha256").read_text()
    assert pinned_release(after) == NEW
    assert f"{'b' * 64}  netbird_{NEW}_linux_amd64.tar.gz" in after
    assert "darwin" not in after
    assert [ln for ln in after.splitlines() if ln.startswith("#")] == [
        ln for ln in before.splitlines() if ln.startswith("#")
    ]
    assert f"({NEW}, linux amd64/arm64)" in (root / "install" / "README.md").read_text()


def test_a_release_that_is_not_newer_changes_nothing(tmp_path):
    root = _checkout(tmp_path)
    current = pinned_release((root / "install" / "netbird.sha256").read_text())

    assert _run(root, f"v{current}") == NOTHING_TO_DO
    assert _run(root, "v9.9.9-rc1") == NOTHING_TO_DO


def test_a_release_without_both_linux_builds_changes_nothing(tmp_path):
    root = _checkout(tmp_path, CHECKSUMS.replace("linux_arm64", "linux_386"))
    before = (root / "install" / "netbird.sha256").read_text()

    assert _run(root) == 1
    assert (root / "install" / "netbird.sha256").read_text() == before
