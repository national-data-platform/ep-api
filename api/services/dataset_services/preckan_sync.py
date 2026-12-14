# api/services/dataset_services/preckan_sync.py
"""
Keep a published dataset's PRE-CKAN submission in step (issue #457).

``POST /dataset/{id}/publish`` copies a local dataset to PRE-CKAN, where it
waits for review, and stores the copy's id on the local dataset in the
``ndp_preckan_id`` extra. Every route that changes or deletes a local
dataset then calls one of the two functions here, following the same rule
as Affinities (#279): the submission follows the dataset.

- :func:`sync_with_preckan` after an update of the dataset or one of its
  resources. A copy still waiting for review is replaced with the dataset's
  current metadata and resources. It keeps its PRE-CKAN name (which can
  differ from the local one) and organization, and stays
  ``status=submitted``.
- :func:`withdraw_from_preckan` after a delete. A copy still waiting for
  review is deleted, so a dataset the Endpoint removed cannot be approved.

Once reviewed, the copy itself is no longer the Endpoint's to change. On
approval, the NDP catalog plugin creates a new dataset in production. Then it
marks the PRE-CKAN copy ``approval_status=approved`` (or ``rejected``) and
deletes it. The local ``status`` extra is set to the outcome so the Endpoint
can tell. When the approved copy also names its production dataset in the
``approved_package_id`` extra (ckanext-ndpcatalogadditions#6), the change
goes to that dataset instead (#460):

- an update goes to the plugin's ``/ndp/ep_update_approved_package``;
- a delete goes to ``/ndp/ep_delete_approved_package``.

Both routes take the same staging key. A plugin without them, or a copy
without the extra, leaves production as it is, as in 1.4.0; see
docs/compatibility-shims.md.

Neither function ever fails the request: a problem reaching PRE-CKAN is
logged and the local change stands.
"""

import logging
from typing import Any, Dict, Optional

import requests

from api.config import catalog_settings, ckan_settings
from api.repositories import CKANRepository
from api.services.dataset_services.publish_dataset import (
    PRECKAN_ID_EXTRA,
    build_preckan_payload,
)

logger = logging.getLogger(__name__)

REVIEW_OUTCOMES = {"approved", "rejected"}

# Set by the catalog plugin on an approved copy (ckanext-ndpcatalogadditions#6)
APPROVED_ID_EXTRA = "approved_package_id"
UPDATE_APPROVED_ROUTE = "/ndp/ep_update_approved_package"
DELETE_APPROVED_ROUTE = "/ndp/ep_delete_approved_package"


def _extras(dataset: Dict[str, Any]) -> Dict[str, Any]:
    extras = dataset.get("extras") or []
    if isinstance(extras, dict):
        return extras
    return {
        item.get("key"): item.get("value") for item in extras if isinstance(item, dict)
    }


def _preckan_id(dataset: Optional[Dict[str, Any]]) -> Optional[str]:
    if not dataset:
        return None
    return _extras(dataset).get(PRECKAN_ID_EXTRA) or None


def _applies(server: str) -> bool:
    # Only changes to the local catalog are followed; a write made directly
    # to PRE-CKAN with ?server=pre_ckan already is the submission.
    return server == "local" and bool(ckan_settings.pre_ckan_enabled)


def _show_copy(preckan: CKANRepository, preckan_id: str) -> Optional[Dict]:
    try:
        return preckan.package_show(id=preckan_id)
    except Exception as exc:
        logger.warning(
            f"PRE-CKAN copy {preckan_id} could not be read ({exc}); "
            "the submission is left as it is."
        )
        return None


def _mirror_review(dataset: Dict[str, Any], copy: Dict[str, Any], local) -> None:
    """Record a review outcome on the local dataset's ``status`` extra."""
    outcome = _extras(copy).get("approval_status")
    if outcome not in REVIEW_OUTCOMES:
        logger.info(
            f"PRE-CKAN copy {copy.get('id')} is {copy.get('state')} without a "
            "review outcome; nothing is sent."
        )
        return
    logger.info(f"PRE-CKAN copy {copy.get('id')} was {outcome}.")
    if _extras(dataset).get("status") == outcome:
        return

    # Imported here: general_dataset imports modules that import this one.
    from api.services.dataset_services.general_dataset import patch_general_dataset

    try:
        patch_general_dataset(
            dataset_id=dataset["id"],
            extras={"status": outcome},
            repository=local,
        )
    except Exception as exc:
        logger.warning(f"Failed to record '{outcome}' on {dataset.get('id')}: {exc}")


def _production_id(copy: Dict[str, Any]) -> Optional[str]:
    """The production dataset an approved copy points at, if the plugin set it."""
    extras = _extras(copy)
    if extras.get("approval_status") != "approved":
        return None
    return extras.get(APPROVED_ID_EXTRA) or None


def _send_to_production(route: str, body: Dict[str, Any]) -> bool:
    """
    POST *body* to one of the catalog plugin's Endpoint routes on PRE-CKAN.

    Returns whether the plugin applied it. A plugin without the route, or one
    that refuses the key, answers with an error that is logged: the production
    copy is then left as it is.
    """
    url = f"{ckan_settings.pre_ckan_url.rstrip('/')}{route}"
    response = requests.post(
        url,
        json=body,
        headers={"Authorization": ckan_settings.pre_ckan_api_key},
        verify=ckan_settings.pre_ckan_verify_ssl,
        timeout=60,
    )
    if response.status_code == 200:
        return True
    logger.warning(
        f"{route} answered {response.status_code} for production dataset "
        f"{body.get('id')} ({response.text[:200]!r}); production is left as it is."
    )
    return False


def sync_with_preckan(dataset_id: Optional[str], server: str = "local") -> None:
    """
    Send a local dataset's current state to its pending PRE-CKAN copy.

    Parameters
    ----------
    dataset_id : str
        Id or name of the local dataset that was just changed.
    server : str
        The catalog the route wrote to; only ``"local"`` is followed.
    """
    if not dataset_id or not _applies(server):
        return

    try:
        local = catalog_settings.local_catalog
        dataset = local.package_show(id=dataset_id)
        preckan_id = _preckan_id(dataset)
        if not preckan_id:
            return

        preckan = CKANRepository(ckan_settings.pre_ckan)
        copy = _show_copy(preckan, preckan_id)
        if copy is None:
            return
        if copy.get("state") != "active":
            _mirror_review(dataset, copy, local)
            production_id = _production_id(copy)
            if production_id:
                payload, resources = build_preckan_payload(dataset, local)
                payload["id"] = production_id
                payload["resources"] = resources
                if _send_to_production(UPDATE_APPROVED_ROUTE, payload):
                    logger.info(
                        f"Production dataset {production_id} updated from {dataset_id}"
                    )
            return

        payload, resources = build_preckan_payload(dataset, local)
        payload["id"] = copy["id"]
        payload["name"] = copy["name"]
        if copy.get("owner_org"):
            payload["owner_org"] = copy["owner_org"]
        payload["resources"] = resources
        preckan.package_update(**payload)
        logger.info(f"PRE-CKAN submission {preckan_id} updated from {dataset_id}")
    except Exception as exc:
        logger.warning(f"Failed to update the PRE-CKAN copy of {dataset_id}: {exc}")


def withdraw_from_preckan(
    dataset: Optional[Dict[str, Any]], server: str = "local"
) -> None:
    """
    Withdraw the pending PRE-CKAN copy of a local dataset that was deleted.

    Parameters
    ----------
    dataset : dict or None
        The local dataset as read before it was deleted.
    server : str
        The catalog the route deleted from; only ``"local"`` is followed.
    """
    preckan_id = _preckan_id(dataset)
    if not preckan_id or not _applies(server):
        return

    try:
        preckan = CKANRepository(ckan_settings.pre_ckan)
        copy = _show_copy(preckan, preckan_id)
        if copy is None:
            return
        if copy.get("state") != "active":
            production_id = _production_id(copy)
            if production_id and _send_to_production(
                DELETE_APPROVED_ROUTE, {"id": production_id}
            ):
                logger.info(f"Production dataset {production_id} deleted")
            return
        # A soft delete, as the review does: the Endpoint's staging key can
        # edit its organization but is not a sysadmin, and purging is.
        preckan.ckan.action.package_delete(id=copy["id"])
        logger.info(f"PRE-CKAN submission {preckan_id} withdrawn")
    except Exception as exc:
        logger.warning(f"Failed to withdraw PRE-CKAN submission {preckan_id}: {exc}")
