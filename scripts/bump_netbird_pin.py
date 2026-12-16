#!/usr/bin/env python3
"""Raise the NetBird client release the installer pins.

``install/netbird.sha256`` names the NetBird client release Endpoints run:
the installer installs it, a re-run updates an older client to it, and
``install/netbird-update.sh`` (a timer on every Endpoint) reads it from
main. The weekly netbird-pin workflow runs this with the newest NetBird
release and its ``netbird_<version>_checksums.txt`` (whose files it has
checked) and opens a pull request. Merging it moves every Endpoint to that
release, so test it on a dev host first.

Exit codes:

- 0: the pin was raised to the new release;
- 10: nothing to do: a prerelease, or a release not newer than the pinned one;
- 1: the tag or the files are not what was expected.
"""

import argparse
import re
import sys
from pathlib import Path

NOTHING_TO_DO = 10
ROOT = Path(__file__).resolve().parent.parent

_RELEASE_RE = re.compile(r"^v?(\d+)\.(\d+)\.(\d+)$")
_PIN_RE = re.compile(
    r"^[0-9a-f]{64}  netbird_([0-9.]+)_linux_(?:amd64|arm64)\.tar\.gz$"
)


def release_number(version):
    """Return ``0.85.1`` (or ``v0.85.1``) as ``(0, 85, 1)``, else None."""
    match = _RELEASE_RE.match(version)
    return tuple(int(part) for part in match.groups()) if match else None


def pinned_release(text):
    """Return the version a netbird.sha256 pins, or None if it is not one."""
    found = {m.group(1) for m in map(_PIN_RE.match, text.splitlines()) if m}
    return found.pop() if len(found) == 1 else None


def linux_checksums(checksums, version):
    """Return the amd64 and arm64 lines of a NetBird checksums file, or None."""
    wanted = [
        f"netbird_{version}_linux_amd64.tar.gz",
        f"netbird_{version}_linux_arm64.tar.gz",
    ]
    lines = {
        line.split("  ", 1)[1]: line
        for line in checksums.splitlines()
        if re.match(r"^[0-9a-f]{64}  \S+$", line)
    }
    if not all(name in lines for name in wanted):
        return None
    return [lines[name] for name in wanted]


def main(argv=None):
    """Raise the pin in install/netbird.sha256 and install/README.md."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("tag", help="the NetBird release, e.g. v0.85.2")
    parser.add_argument("checksums", type=Path, help="its checksums.txt")
    parser.add_argument("--root", type=Path, default=ROOT, help="ep-api checkout")
    args = parser.parse_args(argv)

    tag = args.tag.strip()
    if "-" in tag:
        print(f"{tag} is a prerelease; the pin stays.")
        return NOTHING_TO_DO
    if release_number(tag) is None:
        print(f"{tag!r} is not a release tag like v0.85.2.", file=sys.stderr)
        return 1
    version = tag.lstrip("v")

    pin_file = args.root / "install" / "netbird.sha256"
    text = pin_file.read_text(encoding="utf-8")
    current = pinned_release(text)
    if current is None:
        print(f"{pin_file} does not pin one NetBird release.", file=sys.stderr)
        return 1
    if release_number(version) <= release_number(current):
        print(f"NetBird {current} is pinned; {version} is not newer.")
        return NOTHING_TO_DO

    lines = linux_checksums(args.checksums.read_text(encoding="utf-8"), version)
    if lines is None:
        print(f"No linux amd64/arm64 checksums for {version}.", file=sys.stderr)
        return 1
    comments = [line for line in text.splitlines() if line.startswith("#")]
    pin_file.write_text("\n".join(comments + lines) + "\n", encoding="utf-8")

    readme = args.root / "install" / "README.md"
    old = f"({current}, linux amd64/arm64)"
    if old in readme.read_text(encoding="utf-8"):
        readme.write_text(
            readme.read_text(encoding="utf-8").replace(
                old, f"({version}, linux amd64/arm64)"
            ),
            encoding="utf-8",
        )
    print(f"NetBird client pin: {current} -> {version}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
