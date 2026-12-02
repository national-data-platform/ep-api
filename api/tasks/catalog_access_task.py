"""
Hand the Federation this Endpoint's CKAN URL and API key (#451).

The NDP search engine lists the private datasets of each Endpoint's CKAN for
the members of that Endpoint, so it needs this CKAN's address (over NetBird)
and an API key. The Endpoint sends both to
``PUT <federation>/ep/<FEDERATION_CONFIG_ID>/catalog-access``, signed in as
its own service client (OIDC_SERVICE_CLIENT_ID), with every metrics report.
Only the search engine reads them back from the Federation.

Not through the metrics: that route is unauthenticated, so anyone could send
a report in this Endpoint's name; and the Federation drops a key sent there.

The key is never logged. Nothing is sent when a setting is missing, and a
Federation older than 2.3.0, which lacks the route, is reported once and then
left alone until it is upgraded.
"""

import logging
from typing import Optional

import requests
from fastapi import HTTPException

from api.config.ckan_settings import ckan_settings
from api.config.swagger_settings import swagger_settings
from api.services.auth_services.aai_client import client_login

logger = logging.getLogger(__name__)

# What was last reported, so the same skip or failure is not logged every hour.
_last_outcome: Optional[str] = None


def _report(outcome: str, message: str, level: int = logging.INFO) -> None:
    global _last_outcome
    if outcome != _last_outcome:
        logger.log(level, message)
        _last_outcome = outcome


def federation_url() -> str:
    """The Federation METRICS_ENDPOINT names, without /metrics/."""
    url = (swagger_settings.metrics_endpoint or "").strip().rstrip("/")
    if url.endswith("/metrics"):
        url = url[: -len("/metrics")]
    return url


def missing_settings() -> list:
    """The settings this needs that are empty."""
    key = (ckan_settings.ckan_api_key or "").strip()
    secret = swagger_settings.oidc_service_client_secret.get_secret_value()
    checks = {
        "FEDERATION_CONFIG_ID": swagger_settings.federation_config_id,
        "SEARCH_CKAN_URL": swagger_settings.search_ckan_url,
        "CKAN_API_KEY": "" if key == "your-api-key" else key,
        "OIDC_SERVICE_CLIENT_ID": swagger_settings.oidc_service_client_id,
        "OIDC_SERVICE_CLIENT_SECRET": secret,
        "METRICS_ENDPOINT": federation_url(),
    }
    return [name for name, value in checks.items() if not (value or "").strip()]


def send_catalog_access() -> str:
    """
    Send the catalog access once. Returns what happened: ``sent``,
    ``skipped``, ``unsupported`` (Federation older than 2.3.0) or ``failed``.
    Never raises.
    """
    missing = missing_settings()
    if missing:
        _report(
            "skipped",
            "Catalog access not handed to the Federation for the search engine: "
            f"{', '.join(missing)} not set.",
        )
        return "skipped"

    config_id = swagger_settings.federation_config_id.strip()
    url = f"{federation_url()}/ep/{config_id}/catalog-access"
    try:
        token = client_login(
            swagger_settings.oidc_service_client_id,
            swagger_settings.oidc_service_client_secret.get_secret_value(),
        )
        response = requests.put(
            url,
            json={
                "ckan_url": swagger_settings.search_ckan_url.strip(),
                "ckan_api_key": ckan_settings.ckan_api_key.strip(),
            },
            headers={"Authorization": f"Bearer {token}"},
            timeout=15,
        )
    except HTTPException as exc:
        _report(
            "failed-login",
            f"Catalog access not sent: signing in the service client failed ({exc.detail})",
            logging.WARNING,
        )
        return "failed"
    except requests.exceptions.RequestException as exc:
        _report(
            "failed-request",
            f"Catalog access not sent to {url}: {exc}",
            logging.WARNING,
        )
        return "failed"

    if response.status_code in (404, 405):
        _report(
            "unsupported",
            f"The Federation at {federation_url()} does not take catalog access yet "
            "(it needs 2.3.0 or later); the search engine will not list this "
            "Endpoint's private datasets until it is upgraded.",
            logging.WARNING,
        )
        return "unsupported"
    if not response.ok:
        _report(
            f"failed-{response.status_code}",
            f"The Federation refused the catalog access: HTTP {response.status_code} "
            f"{response.text[:200]}",
            logging.WARNING,
        )
        return "failed"

    _report(
        "sent", f"Catalog access handed to the Federation for configuration {config_id}"
    )
    return "sent"
