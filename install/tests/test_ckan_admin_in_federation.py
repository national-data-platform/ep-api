"""
The CKAN admin is the one registered in the Federation (issue #449).

When the installer registers an Endpoint whose CKAN it installs, it asks for
the CKAN admin username and password, warns that the password is stored in
the Federation, and sends both. With ``--config-id`` it creates CKAN with the
username and password of the configuration, unless ``--ckan-sysadmin`` or
``--ckan-password`` say otherwise.

A stand-in Federation answers the registration and the configuration, and
plays the installed CKAN; Docker
is a stub that plays a CKAN that starts and mints a token.
"""

import base64
import json
import os
import pty
import re
import select
import shutil
import socket
import subprocess
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
BASH = shutil.which("bash")

pytestmark = pytest.mark.skipif(
    BASH is None or os.name == "nt" or shutil.which("curl") is None,
    reason="needs bash, curl and a pseudo-terminal",
)

CONFIG_ID = "cfg449"
# An access token's shape: the installer reads the user id (sub) from it.
TOKEN = (
    ".".join(
        base64.urlsafe_b64encode(json.dumps(part).encode()).decode().rstrip("=")
        for part in ({"alg": "none"}, {"sub": "user-449"})
    )
    + ".c2ln"
)

DOCKER_STUB = """#!/bin/sh
case "$*" in
  *"ps -q"*) echo cid449 ;;
  inspect*) echo healthy ;;
  *"token add"*) echo eyJhbGciOiJIUzI1NiJ9.eyJqdGkiOiJ0ZXN0NDQ5In0.c2lnbmF0dXJl ;;
  exec*) echo /srv/app/ckan.ini ;;
esac
exit 0
"""


def _free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


@pytest.fixture
def federation():
    seen = {"registered": None, "config": {}}

    class Handler(BaseHTTPRequestHandler):
        def _answer(self, status, data):
            body = json.dumps(data).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self):
            length = int(self.headers.get("Content-Length") or 0)
            payload = json.loads(self.rfile.read(length) or b"{}")
            if self.path.rstrip("/") == "/ep/simple":
                seen["registered"] = payload
                seen["config"].update(
                    ckan_name=payload.get("ckan_name"),
                    ckan_password=payload.get("ckan_password"),
                )
                self._answer(201, {"document_id": CONFIG_ID})
            else:
                self._answer(404, {"detail": "no"})

        def do_GET(self):
            if self.path.startswith("/api/3/action/"):
                # The same server plays the installed CKAN.
                self._answer(200, {"success": True})
            elif self.path == f"/ep/{CONFIG_ID}":
                self._answer(
                    200,
                    {
                        "_id": CONFIG_ID,
                        "organization": "ORG-449",
                        "ep_name": "EP-449",
                        **seen["config"],
                    },
                )
            else:
                self._answer(404, {"detail": "no"})

        def do_PUT(self):
            self._answer(200, {})

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    seen["url"] = f"http://127.0.0.1:{server.server_address[1]}"
    yield seen
    server.shutdown()


@pytest.fixture
def checkout(tmp_path):
    root = tmp_path / "ep-api"
    shutil.copytree(REPO / "install", root / "install")
    shutil.copy(REPO / "example.env", root / "example.env")
    shutil.copy(REPO / "docker-compose.yml", root / "docker-compose.yml")
    stubs = tmp_path / "bin"
    stubs.mkdir()
    (stubs / "docker").write_text(DOCKER_STUB, encoding="utf-8")
    (stubs / "docker").chmod(0o755)
    # A CKAN checkout already in place, so nothing is cloned.
    ckan_dir = tmp_path / "ckan"
    (ckan_dir / ".git").mkdir(parents=True)
    (ckan_dir / ".env.example").write_text("CKAN_SITE_URL=\n", encoding="utf-8")
    token_file = tmp_path / "ndp-token"
    token_file.write_text(TOKEN + "\n", encoding="utf-8")
    return {"root": root, "stubs": stubs, "ckan_dir": ckan_dir, "token": token_file}


def _ckan_args(checkout, federation):
    return [
        "--federation-url",
        federation["url"],
        "--ndp-token-file",
        str(checkout["token"]),
        "--backend",
        "ckan",
        "--ckan-dir",
        str(checkout["ckan_dir"]),
        "--ckan-site-url",
        federation["url"],
        "--ckan-ssl-port",
        str(_free_port()),
        "--ckan-http-port",
        str(_free_port()),
        "--ckan-app-port",
        str(_free_port()),
        "--no-netbird",
        "--no-start",
    ]


def _env():
    return {
        **os.environ,
        "TERM": "dumb",
    }


def _install(checkout, federation, *args):
    env = _env()
    env["PATH"] = f"{checkout['stubs']}{os.pathsep}{env['PATH']}"
    return subprocess.run(
        [
            BASH,
            str(checkout["root"] / "install" / "install.sh"),
            "--config-id",
            CONFIG_ID,
            *_ckan_args(checkout, federation),
            *args,
            "--yes",
        ],
        capture_output=True,
        text=True,
        timeout=180,
        env=env,
        stdin=subprocess.DEVNULL,
    )


def _ckan_env(checkout):
    text = (checkout["ckan_dir"] / ".env").read_text(encoding="utf-8")
    return dict(line.split("=", 1) for line in text.splitlines() if "=" in line)


def test_ckan_is_created_with_the_admin_of_the_configuration(checkout, federation):
    federation["config"].update(ckan_name="lab_admin", ckan_password="fed-pass-449")

    result = _install(checkout, federation)

    assert result.returncode == 0, result.stdout + result.stderr
    ckan = _ckan_env(checkout)
    assert ckan["CKAN_SYSADMIN_NAME"] == "lab_admin"
    assert ckan["CKAN_SYSADMIN_PASSWORD"] == "fed-pass-449"
    assert "fed-pass-449" not in result.stdout + result.stderr


def test_the_command_line_wins_over_the_configuration(checkout, federation):
    federation["config"].update(ckan_name="lab_admin", ckan_password="fed-pass-449")

    result = _install(
        checkout,
        federation,
        "--ckan-sysadmin",
        "cli_admin",
        "--ckan-password",
        "cli-pass-449",
    )

    assert result.returncode == 0, result.stdout + result.stderr
    ckan = _ckan_env(checkout)
    assert ckan["CKAN_SYSADMIN_NAME"] == "cli_admin"
    assert ckan["CKAN_SYSADMIN_PASSWORD"] == "cli-pass-449"


def test_without_an_admin_in_the_configuration_it_is_generated(checkout, federation):
    federation["config"].update(ckan_name="", ckan_password="")

    result = _install(checkout, federation)

    assert result.returncode == 0, result.stdout + result.stderr
    ckan = _ckan_env(checkout)
    assert ckan["CKAN_SYSADMIN_NAME"] == "ckan_admin"
    assert len(ckan["CKAN_SYSADMIN_PASSWORD"]) >= 8


def test_a_password_ckan_would_refuse_is_not_used(checkout, federation):
    federation["config"].update(ckan_name="lab_admin", ckan_password="short")

    result = _install(checkout, federation)

    assert result.returncode == 0, result.stdout + result.stderr
    ckan = _ckan_env(checkout)
    assert ckan["CKAN_SYSADMIN_NAME"] == "lab_admin"
    assert ckan["CKAN_SYSADMIN_PASSWORD"] != "short"
    assert len(ckan["CKAN_SYSADMIN_PASSWORD"]) >= 8


ANSWERS = (
    ("Register this Endpoint", "y"),
    ("Contact email", "owner@example.org"),
    ("Organization", "ORG-449"),
    ("Endpoint name", "EP-449"),
    ("CKAN admin username", "lab_admin"),
    ("CKAN admin password", "typed-pass-449"),
)


def _register_interactively(checkout, federation):
    env = _env()
    env["PATH"] = f"{checkout['stubs']}{os.pathsep}{env['PATH']}"
    main, child = pty.openpty()
    process = subprocess.Popen(
        [
            BASH,
            str(checkout["root"] / "install" / "install.sh"),
            *_ckan_args(checkout, federation),
        ],
        stdin=child,
        stdout=child,
        stderr=child,
        env=env,
        cwd=checkout["root"],
        close_fds=True,
    )
    os.close(child)
    output, pending = "", ""
    deadline = time.time() + 180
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
                answer = next(
                    (reply for prompt, reply in ANSWERS if prompt in last), ""
                )
                os.write(main, answer.encode() + b"\n")
                pending = ""
        elif process.poll() is not None:
            break
    try:
        process.wait(timeout=30)
    except subprocess.TimeoutExpired:
        process.kill()
        os.close(main)
        pytest.fail(
            "install.sh did not finish; it was waiting after:\n" + output[-2000:]
        )
    os.close(main)
    return process.returncode, output


def test_registering_sends_the_ckan_admin_and_warns_it_is_stored(checkout, federation):
    code, output = _register_interactively(checkout, federation)

    assert code == 0, output
    assert federation["registered"]["ckan_name"] == "lab_admin"
    assert federation["registered"]["ckan_password"] == "typed-pass-449"
    flat = re.sub(r"\s+", " ", output)
    assert "STORED IN THE NDP FEDERATION" in flat
    assert "Do NOT use a password you use" in flat
    assert "typed-pass-449" not in output
    ckan = _ckan_env(checkout)
    assert ckan["CKAN_SYSADMIN_NAME"] == "lab_admin"
    assert ckan["CKAN_SYSADMIN_PASSWORD"] == "typed-pass-449"


def test_the_help_warns_that_the_password_is_stored():
    result = subprocess.run(
        [BASH, str(REPO / "install" / "install.sh"), "--help"],
        capture_output=True,
        text=True,
        timeout=30,
    )

    flat = re.sub(r"\s+", " ", result.stdout)
    assert "IMPORTANT: the password is stored in the Federation" in flat
