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
        checkout, federation, "--search-ckan-url", "http://100.92.10.4:5000"
    )

    assert result.returncode == 0, result.stdout + result.stderr
    env = _endpoint_env(checkout)
    assert env["FEDERATION_CONFIG_ID"] == CONFIG_ID
    assert env["SEARCH_CKAN_URL"] == "http://100.92.10.4:5000"
    assert "admin key" in result.stdout + result.stderr


def test_without_netbird_or_the_flag_no_search_url_is_written(checkout, federation):
    result = _install(checkout, federation)

    assert result.returncode == 0, result.stdout + result.stderr
    env = _endpoint_env(checkout)
    assert env["FEDERATION_CONFIG_ID"] == CONFIG_ID
    assert env.get("SEARCH_CKAN_URL", "") == ""
    assert "--search-ckan-url" in result.stdout + result.stderr
