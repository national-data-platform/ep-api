"""
The Endpoint hands the Federation its CKAN URL and API key (#451).

The NDP search engine lists each Endpoint's private datasets for its members,
reading the Endpoint's CKAN over NetBird with its API key. The Endpoint sends
both to ``PUT <federation>/ep/<config id>/catalog-access`` with every metrics
report, signed in as its own service client, never through the
unauthenticated metrics. The key is never logged.
"""

import logging
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
import requests
from fastapi import HTTPException
from pydantic import SecretStr

from api.tasks import catalog_access_task as task

KEY = "ckan-admin-key-329"
CONFIG_ID = "6966cbcf9713c07ef570f388"


@pytest.fixture(autouse=True)
def fresh():
    task._last_outcome = None
    yield


@pytest.fixture
def configured():
    swagger = SimpleNamespace(
        metrics_endpoint="https://test.federation.example/metrics/",
        federation_config_id=CONFIG_ID,
        search_ckan_url="http://100.92.10.4:5000",
        oidc_service_client_id=f"ep-{CONFIG_ID}",
        oidc_service_client_secret=SecretStr("client-secret"),
    )
    ckan = SimpleNamespace(ckan_api_key=KEY)
    with (
        patch.object(task, "swagger_settings", swagger),
        patch.object(task, "ckan_settings", ckan),
    ):
        yield swagger, ckan


def _answer(status, text=""):
    response = MagicMock(status_code=status, ok=200 <= status < 300, text=text)
    return response


def test_it_sends_the_ckan_signed_in_as_its_own_client(configured, caplog):
    with (
        patch.object(task, "client_login", return_value="client-token") as login,
        patch.object(task.requests, "put", return_value=_answer(200)) as put,
        caplog.at_level(logging.DEBUG),
    ):
        assert task.send_catalog_access() == "sent"

    login.assert_called_once_with(f"ep-{CONFIG_ID}", "client-secret")
    url = put.call_args.args[0]
    assert url == f"https://test.federation.example/ep/{CONFIG_ID}/catalog-access"
    assert put.call_args.kwargs["json"] == {
        "ckan_url": "http://100.92.10.4:5000",
        "ckan_api_key": KEY,
    }
    assert put.call_args.kwargs["headers"] == {"Authorization": "Bearer client-token"}
    assert KEY not in caplog.text
    assert "client-secret" not in caplog.text


@pytest.mark.parametrize(
    "field, setting",
    [
        ("swagger", "federation_config_id"),
        ("swagger", "search_ckan_url"),
        ("swagger", "oidc_service_client_id"),
        ("ckan", "ckan_api_key"),
    ],
)
def test_nothing_is_sent_without_a_setting(configured, field, setting):
    swagger, ckan = configured
    setattr(swagger if field == "swagger" else ckan, setting, "")
    with (
        patch.object(task, "client_login") as login,
        patch.object(task.requests, "put") as put,
    ):
        assert task.send_catalog_access() == "skipped"
    login.assert_not_called()
    put.assert_not_called()


def test_the_example_placeholder_key_is_not_sent(configured):
    configured[1].ckan_api_key = "your-api-key"
    with patch.object(task.requests, "put") as put:
        assert task.send_catalog_access() == "skipped"
    put.assert_not_called()


def test_without_a_client_secret_nothing_is_sent(configured):
    configured[0].oidc_service_client_secret = SecretStr("")
    with patch.object(task.requests, "put") as put:
        assert task.send_catalog_access() == "skipped"
    put.assert_not_called()


@pytest.mark.parametrize("status", [404, 405])
def test_an_older_federation_is_reported_once(configured, caplog, status):
    with (
        patch.object(task, "client_login", return_value="t"),
        patch.object(task.requests, "put", return_value=_answer(status)),
        caplog.at_level(logging.WARNING),
    ):
        assert task.send_catalog_access() == "unsupported"
        assert task.send_catalog_access() == "unsupported"
    assert caplog.text.count("2.3.0 or later") == 1


def test_a_refusal_is_reported_without_raising(configured, caplog):
    with (
        patch.object(task, "client_login", return_value="t"),
        patch.object(
            task.requests,
            "put",
            return_value=_answer(403, "not this Endpoint's client"),
        ),
        caplog.at_level(logging.WARNING),
    ):
        assert task.send_catalog_access() == "failed"
    assert "HTTP 403" in caplog.text
    assert KEY not in caplog.text


def test_a_failed_sign_in_is_reported_without_raising(configured, caplog):
    with (
        patch.object(
            task,
            "client_login",
            side_effect=HTTPException(status_code=503, detail="refused"),
        ),
        patch.object(task.requests, "put") as put,
        caplog.at_level(logging.WARNING),
    ):
        assert task.send_catalog_access() == "failed"
    put.assert_not_called()
    assert "refused" in caplog.text


def test_an_unreachable_federation_is_reported_without_raising(configured):
    with (
        patch.object(task, "client_login", return_value="t"),
        patch.object(
            task.requests,
            "put",
            side_effect=requests.exceptions.ConnectionError("down"),
        ),
    ):
        assert task.send_catalog_access() == "failed"


@pytest.mark.parametrize(
    "endpoint, expected",
    [
        ("https://federation.example/metrics/", "https://federation.example"),
        ("https://federation.example/test/metrics", "https://federation.example/test"),
        ("", ""),
    ],
)
def test_the_federation_is_the_one_metrics_go_to(configured, endpoint, expected):
    configured[0].metrics_endpoint = endpoint
    assert task.federation_url() == expected


@pytest.mark.asyncio
async def test_the_metrics_loop_sends_it_even_when_not_public():
    import asyncio

    from api.tasks import metrics_task

    sent = []
    with (
        patch.object(metrics_task, "send_catalog_access", lambda: sent.append(1)),
        patch.object(metrics_task.swagger_settings, "is_public", False),
        patch.object(metrics_task.swagger_settings, "metrics_interval_seconds", 3600),
    ):
        loop = asyncio.create_task(metrics_task.record_system_metrics())
        for _ in range(100):
            await asyncio.sleep(0.05)
            if sent:
                break
        loop.cancel()
    assert sent
