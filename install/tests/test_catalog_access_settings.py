"""
The installer writes what the Endpoint needs to hand its CKAN to the search
engine (#451): FEDERATION_CONFIG_ID, and SEARCH_CKAN_URL, the CKAN as the
search engine reaches it over NetBird.

Same stand-ins as test_ckan_admin_in_federation: a fake Federation that also
plays the installed CKAN, and a Docker stub.
"""

from test_ckan_admin_in_federation import (  # noqa: F401  (fixtures)
    CONFIG_ID,
    _install,
    checkout,
    federation,
)


def _endpoint_env(checkout):
    text = (checkout["root"] / ".env").read_text(encoding="utf-8")
    return dict(
        (key, value.strip('"'))
        for key, value in (
            line.split("=", 1) for line in text.splitlines() if "=" in line
        )
        if not key.startswith("#")
    )


def test_the_configuration_id_and_the_search_url_are_written(checkout, federation):
    result = _install(
        checkout, federation, "--search-ckan-url", "https://100.92.10.4:8443"
    )

    assert result.returncode == 0, result.stdout + result.stderr
    env = _endpoint_env(checkout)
    assert env["FEDERATION_CONFIG_ID"] == CONFIG_ID
    assert env["SEARCH_CKAN_URL"] == "https://100.92.10.4:8443"
    assert "admin key" in result.stdout + result.stderr


def test_without_netbird_or_the_flag_no_search_url_is_written(checkout, federation):
    result = _install(checkout, federation)

    assert result.returncode == 0, result.stdout + result.stderr
    env = _endpoint_env(checkout)
    assert env["FEDERATION_CONFIG_ID"] == CONFIG_ID
    assert env.get("SEARCH_CKAN_URL", "") == ""
    assert "--search-ckan-url" in result.stdout + result.stderr


NETBIRD_URL = "https://netbird.example.org"


def test_by_default_the_search_url_is_the_ckan_https_port_over_netbird(
    checkout, federation
):
    """The CKAN stack publishes only its nginx https port (real install,
    2026-12-02): http://<NetBird IP>:<app port> did not answer."""
    import os
    import subprocess

    from test_ckan_admin_in_federation import BASH, _ckan_args, _env

    federation["config"]["netbird_management_url"] = NETBIRD_URL
    netbird = checkout["stubs"] / "netbird"
    netbird.write_text(
        "#!/bin/sh\n"
        '[ "$1" = status ] && printf \'{"management":{"url":"'
        + NETBIRD_URL
        + '","connected":true},"netbirdIp":"100.64.0.7/16"}\'\n'
        "exit 0\n",
        encoding="utf-8",
    )
    netbird.chmod(0o755)
    args = [a for a in _ckan_args(checkout, federation) if a != "--no-netbird"]
    ssl_port = args[args.index("--ckan-ssl-port") + 1]
    env = _env()
    env["PATH"] = f"{checkout['stubs']}{os.pathsep}{env['PATH']}"

    result = subprocess.run(
        [
            BASH,
            str(checkout["root"] / "install" / "install.sh"),
            "--config-id",
            CONFIG_ID,
            *args,
            "--yes",
        ],
        capture_output=True,
        text=True,
        timeout=180,
        env=env,
        stdin=subprocess.DEVNULL,
    )

    assert result.returncode == 0, result.stdout + result.stderr
    assert (
        _endpoint_env(checkout)["SEARCH_CKAN_URL"] == f"https://100.64.0.7:{ssl_port}"
    )


def test_a_reinstall_keeps_the_reused_ckans_port_in_the_search_url(
    checkout, federation
):
    """Re-running proposes a free CKAN port, but the CKAN installed earlier is
    reused on the port it was started on; the search URL must name that one
    (issue #454, upgrading the test Endpoint to 1.3.1)."""
    import os
    import subprocess

    from test_ckan_admin_in_federation import BASH, _ckan_args, _env, _free_port

    federation["config"]["netbird_management_url"] = NETBIRD_URL
    netbird = checkout["stubs"] / "netbird"
    netbird.write_text(
        "#!/bin/sh\n"
        '[ "$1" = status ] && printf \'{"management":{"url":"'
        + NETBIRD_URL
        + '","connected":true},"netbirdIp":"100.64.0.7/16"}\'\n'
        "exit 0\n",
        encoding="utf-8",
    )
    netbird.chmod(0o755)
    env = _env()
    env["PATH"] = f"{checkout['stubs']}{os.pathsep}{env['PATH']}"

    def run(args):
        return subprocess.run(
            [
                BASH,
                str(checkout["root"] / "install" / "install.sh"),
                "--config-id",
                CONFIG_ID,
                *args,
                "--yes",
            ],
            capture_output=True,
            text=True,
            timeout=180,
            env=env,
            stdin=subprocess.DEVNULL,
        )

    first = [a for a in _ckan_args(checkout, federation) if a != "--no-netbird"]
    installed_port = first[first.index("--ckan-ssl-port") + 1]
    result = run(first)
    assert result.returncode == 0, result.stdout + result.stderr

    second = list(first)
    second[second.index("--ckan-ssl-port") + 1] = str(_free_port())
    result = run(second)

    assert result.returncode == 0, result.stdout + result.stderr
    assert "reusing its API key" in result.stdout + result.stderr
    assert (
        _endpoint_env(checkout)["SEARCH_CKAN_URL"]
        == f"https://100.64.0.7:{installed_port}"
    )
