"""
In an interactive run, a yes/no question offers what its flag set (#443).

"Enable access requests?" always offered no, so `install.sh --access-requests`
run in a terminal and answered with Enter installed the Endpoint without them
and without the MongoDB they need. The S3 questions did the same with
`--s3`, `--s3-endpoint` and `--s3-secure`. The default now follows the flag.

With `--env test`, the access-token hint names the test platform, whose
identity provider issues the tokens the test Federation accepts.

The prompts only appear on a terminal, so the installer runs under a
pseudo-terminal, with every question answered by pressing Enter (except the
offer to register with the Federation, answered no).
"""

import os
import pty
import select
import shutil
import subprocess
import time
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
BASH = shutil.which("bash")

pytestmark = pytest.mark.skipif(
    BASH is None or os.name == "nt",
    reason="needs bash and a pseudo-terminal",
)


@pytest.fixture
def checkout(tmp_path):
    copy = tmp_path / "ep-api"
    shutil.copytree(REPO / "install", copy / "install")
    shutil.copy(REPO / "example.env", copy / "example.env")
    stubs = tmp_path / "bin"
    stubs.mkdir()
    for name, body in (("docker", "exit 0"), ("curl", "printf 000\nexit 7")):
        (stubs / name).write_text(f"#!/bin/sh\n{body}\n", encoding="utf-8")
        (stubs / name).chmod(0o755)
    return copy, stubs


def _run_pressing_enter(checkout, *args):
    copy, stubs = checkout
    env = {
        **os.environ,
        "PATH": f"{stubs}{os.pathsep}{os.environ['PATH']}",
        "TERM": "dumb",
    }
    main, child = pty.openpty()
    process = subprocess.Popen(
        [BASH, str(copy / "install" / "install.sh"), "--dry-run", *args],
        stdin=child,
        stdout=child,
        stderr=child,
        env=env,
        cwd=copy,
        close_fds=True,
    )
    os.close(child)
    output, pending = "", ""
    deadline = time.time() + 120
    while time.time() < deadline:
        ready, _, _ = select.select([main], [], [], 0.5)
        if ready:
            try:
                chunk = os.read(main, 4096).decode(errors="replace")
            except OSError:
                break
            if not chunk:
                break
            output += chunk
            pending += chunk
            last = pending.rstrip(" ").splitlines()[-1] if pending.strip() else ""
            if last.endswith(":"):
                # Enter everywhere, except: do not register with the real
                # Federation.
                answer = b"n\n" if "Register this Endpoint" in last else b"\n"
                os.write(main, answer)
                pending = ""
        elif process.poll() is not None:
            break
    try:
        process.wait(timeout=30)
    except subprocess.TimeoutExpired:
        # Show where the installer stopped instead of only the timeout
        # (issue #404).
        process.kill()
        os.close(main)
        pytest.fail(
            "install.sh did not finish; it was waiting after:\n" + output[-2000:]
        )
    os.close(main)
    lines = [line.strip() for line in output.splitlines()]
    return process.returncode, output, lines


def test_enter_keeps_access_requests_given_on_the_command_line(checkout):
    code, output, lines = _run_pressing_enter(checkout, "--access-requests")

    assert "Enable access requests? [Y/n]:" in output, output
    assert "ENABLE_ACCESS_REQUESTS=True" in lines, output
    assert code == 0, output


def test_without_the_flag_access_requests_stay_off(checkout):
    code, output, lines = _run_pressing_enter(checkout)

    assert "Enable access requests? [y/N]:" in output, output
    assert "ENABLE_ACCESS_REQUESTS=False" in lines, output
    assert code == 0, output


def test_enter_keeps_the_bundled_s3_given_on_the_command_line(checkout):
    code, output, lines = _run_pressing_enter(checkout, "--s3")

    assert "Enable S3 object storage? [Y/n]:" in output, output
    assert "S3_ENABLED=True" in lines, output
    assert code == 0, output


def test_enter_keeps_an_existing_s3_given_on_the_command_line(checkout):
    code, output, lines = _run_pressing_enter(
        checkout,
        "--s3-endpoint",
        "s3.example:9000",
        "--s3-access-key",
        "the-access-key",
        "--s3-secret-key",
        "the-secret-key",
        "--s3-secure",
    )

    assert "Choice [2]:" in output, output
    assert "[s3.example:9000]:" in output, output
    assert "Use https to reach it? [Y/n]:" in output, output
    assert "S3_ENDPOINT=s3.example:9000" in lines, output
    assert "S3_SECURE=True" in lines, output
    assert code == 0, output


def _token_hint(*args):
    """The text of the access-token section, as register_with_federation
    prints it, for the Federation chosen by *args."""
    script = REPO / "install" / "install.sh"
    source = script.read_text(encoding="utf-8")
    start = source.index("default_idp_url() {")
    end = source.index("# Only the host: the AAI API")
    constants = "\n".join(
        line
        for line in source.splitlines()
        if line.startswith(("FEDERATION_URL_", "IDP_URL_", "PLATFORM_URL_"))
    )
    federation_env, federation_url = args
    program = (
        f"{constants}\nfederation_env={federation_env!r}\n"
        f"federation_url={federation_url!r}\n{source[start:end]}\n"
        "default_platform_url\n"
    )
    return subprocess.run(
        [BASH, "-c", program], capture_output=True, text=True, check=True
    ).stdout.strip()


@pytest.mark.parametrize(
    "federation_env, federation_url, platform",
    [
        ("test", "https://test.federation.ndp.utah.edu", "https://ndp-test.sdsc.edu/"),
        ("", "https://test.federation.ndp.utah.edu", "https://ndp-test.sdsc.edu/"),
        ("", "https://federation.ndp.utah.edu", "https://nationaldataplatform.org/"),
    ],
)
def test_the_token_comes_from_the_platform_of_the_federation(
    federation_env, federation_url, platform
):
    assert _token_hint(federation_env, federation_url) == platform


def test_the_token_hints_use_the_platform_of_the_federation():
    source = (REPO / "install" / "install.sh").read_text(encoding="utf-8")
    assert "https://nationaldataplatform.org/ (sign in" not in source
    assert "$(default_platform_url) (sign in, then open your user panel)." in source
    assert "$(default_platform_url) and run the installer again." in source
