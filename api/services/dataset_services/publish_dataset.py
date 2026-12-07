# api/services/dataset_services/publish_dataset.py

"""Service for publishing datasets from local catalog to PRE-CKAN."""

import logging
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

from api.config import catalog_settings, ckan_settings
from api.repositories import CKANRepository

logger = logging.getLogger(__name__)


class PreCkanPublishError(Exception):
    """
    A publish the staging catalog refused, carrying how to report it.

    The failure used to leave the service as a bare ``Exception`` and the
    route answered 500 for every one of them, so an authorization refusal
    — the commonest misconfiguration — was indistinguishable from the
    catalog being down (issue #263). The status belongs to the code that
    knows which failure it was, not to the route guessing from text.
    """

    def __init__(self, detail: str, status_code: int):
        super().__init__(detail)
        self.detail = detail
        self.status_code = status_code


def _describe(exc: Exception) -> str:
    """
    Describe an exception so the reason survives an empty message.

    ``ckanapi`` raises its errors with the response body when there is
    one, but ``str(NotAuthorized())`` is the string ``"None"``. Naming
    the class keeps a failure identifiable when its message is not.
    """
    detail = str(exc)
    if not detail or detail == "None":
        return type(exc).__name__
    return f"{type(exc).__name__}: {detail}"


# Fields to exclude when copying dataset to PRE-CKAN
EXCLUDED_FIELDS = {
    "id",
    "revision_id",
    "metadata_created",
    "metadata_modified",
    "creator_user_id",
    "state",
    "type",
    "num_resources",
    "num_tags",
    "relationships_as_subject",
    "relationships_as_object",
    "isopen",
    "organization",
}

SUBMITTED_STATUS_EXTRA = {"key": "status", "value": "submitted"}

# Local extra that records which PRE-CKAN dataset a publish created, so later
# changes to the local dataset can follow it there (issue #457). The name can
# differ from the local one (see the auto-rename below), so the id is kept.
PRECKAN_ID_EXTRA = "ndp_preckan_id"

# Resource fields CKAN manages itself; they are not copied to PRE-CKAN.
EXCLUDED_RESOURCE_FIELDS = {
    "id",
    "package_id",
    "revision_id",
    "created",
    "metadata_modified",
    "state",
    "position",
    "datastore_active",
    "url_type",
    "hash",
    "size",
    "cache_url",
    "cache_last_updated",
    "last_modified",
}


def _publish_failure(
    exc: Exception, dataset_dict: Dict[str, Any]
) -> PreCkanPublishError:
    """
    Turn a refusal from the staging catalog into a reportable failure.

    The status comes from the type ``ckanapi`` raised, not from matching
    English text: a refused write is the caller's problem to fix (403), a
    rejected payload is a bad request (400), and anything else is the
    remote catalog failing us (502) rather than this Endpoint breaking
    (issue #263).

    Parameters
    ----------
    exc : Exception
        What the staging catalog raised.
    dataset_dict : Dict[str, Any]
        The dataset as sent, used to explain an unset organization.

    Returns
    -------
    PreCkanPublishError
        Carrying the description and the status to answer with.
    """
    from ckanapi.errors import NotAuthorized, ValidationError

    described = _describe(exc)
    if isinstance(exc, NotAuthorized):
        status_code = 403
    elif isinstance(exc, ValidationError):
        status_code = 400
    else:
        status_code = 502

    hint = _empty_organization_hint(described, dataset_dict)
    return PreCkanPublishError(
        f"Error creating dataset in PRE-CKAN: {described}{hint}", status_code
    )


def _empty_organization_hint(error_msg: str, dataset_dict: Dict[str, Any]) -> str:
    """
    Explain an authorization failure caused by an unset staging organization.

    With ``PRE_CKAN_ORGANIZATION`` empty a promoted dataset keeps the
    organization it has locally, and the staging credentials are normally
    scoped to one organization of their own, so the write is refused. The
    rejection names a user the operator never chose and an organization
    they never typed, with nothing tying it to a setting that is empty —
    which is how an Endpoint in the field sat unable to publish while
    reporting the staging catalog as connected (issue #274).

    Parameters
    ----------
    error_msg : str
        The message the staging catalog rejected the write with.
    dataset_dict : Dict[str, Any]
        The dataset as it was sent, used to name the organization it
        carried.

    Returns
    -------
    str
        The explanation to append, or an empty string when it does not
        apply — another kind of failure, or the setting is configured.
    """
    if ckan_settings.pre_ckan_organization:
        return ""
    # "NotAuthorized" covers the bare refusal, whose message is empty and
    # which is described by its class name instead.
    if not any(
        marker in error_msg
        for marker in (
            "Access denied",
            "Authorization Error",
            "not authorized",
            "NotAuthorized",
        )
    ):
        return ""
    return (
        f" PRE_CKAN_ORGANIZATION is not set, so the dataset was sent with its "
        f"local organization '{dataset_dict.get('owner_org')}', which the "
        f"PRE-CKAN credentials are usually not allowed to write to. Set "
        f"PRE_CKAN_ORGANIZATION to the organization those credentials own."
    )


def _with_submitted_status(
    extras: Optional[List[Dict[str, Any]]],
) -> List[Dict[str, Any]]:
    """
    Return a new extras list carrying ``status=submitted``.

    Any pre-existing ``status`` entry is dropped so that re-publishing a
    previously approved or rejected dataset always resets it to a fresh
    submission.
    """
    cleaned = [
        extra
        for extra in (extras or [])
        if not (isinstance(extra, dict) and extra.get("key") == "status")
    ]
    cleaned.append(dict(SUBMITTED_STATUS_EXTRA))
    return cleaned


def with_extra(
    extras: Optional[List[Dict[str, Any]]], key: str, value: str
) -> List[Dict[str, Any]]:
    """Return a new extras list where ``key`` is set to ``value`` exactly once."""
    cleaned = [
        extra
        for extra in (extras or [])
        if not (isinstance(extra, dict) and extra.get("key") == key)
    ]
    cleaned.append({"key": key, "value": value})
    return cleaned


def build_preckan_payload(
    dataset: Dict[str, Any], local_repository
) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    """
    Turn a local dataset into what is sent to PRE-CKAN.

    Used by the first publish and by every later sync of the submission
    (issue #457), so both send the same thing: the dataset without the
    fields CKAN manages, in the staging organization, marked
    ``status=submitted``, and its resources without their CKAN fields.

    Parameters
    ----------
    dataset : Dict[str, Any]
        The dataset as the local catalog returns it.
    local_repository
        The local catalog, used to name the organization when
        ``PRE_CKAN_ORGANIZATION`` is not set.

    Returns
    -------
    Tuple[Dict[str, Any], List[Dict[str, Any]]]
        The dataset fields (without resources) and the resources.
    """
    dataset_dict = {
        key: value
        for key, value in dataset.items()
        if key not in EXCLUDED_FIELDS and value is not None
    }

    # Override owner_org with PRE-CKAN organization if configured
    if ckan_settings.pre_ckan_organization:
        original_org = dataset_dict.get("owner_org", "none")
        dataset_dict["owner_org"] = ckan_settings.pre_ckan_organization
        logger.info(
            f"Using PRE-CKAN organization '{ckan_settings.pre_ckan_organization}' "
            f"(original: '{original_org}')"
        )
    else:
        # Publishing without it works only where the staging catalog holds
        # the same organizations and the credentials can write to them.
        # Everywhere else this is what makes the write be refused, so it is
        # said out loud before the attempt rather than guessed at
        # afterwards (issue #274).
        logger.warning(
            "PRE_CKAN_ORGANIZATION is not set; the dataset keeps its local "
            "organization and PRE-CKAN will refuse the write unless those "
            "credentials own it."
        )
        # Resolve owner_org: if it's a UUID, get the org name from local catalog
        owner_org = dataset_dict.get("owner_org")
        if owner_org:
            try:
                org = local_repository.organization_show(id=owner_org)
                # Use org name instead of UUID for PRE-CKAN compatibility
                dataset_dict["owner_org"] = org.get("name", owner_org)
                logger.info(
                    f"Resolved owner_org '{owner_org}' to '{dataset_dict['owner_org']}'"
                )
            except Exception:
                # If we can't resolve, keep original value
                logger.warning(
                    f"Could not resolve owner_org '{owner_org}', using as-is"
                )

    # Mark the Pre-CKAN copy as freshly submitted for review. Any previous
    # status entry is dropped so re-published datasets always go back to
    # the start of the review queue.
    dataset_dict["extras"] = _with_submitted_status(dataset_dict.get("extras"))

    # The link back to the PRE-CKAN copy is the Endpoint's own bookkeeping.
    dataset_dict["extras"] = [
        extra
        for extra in dataset_dict["extras"]
        if not (isinstance(extra, dict) and extra.get("key") == PRECKAN_ID_EXTRA)
    ]

    # Extract resources to create separately, without their system fields
    resources = dataset_dict.pop("resources", None) or []
    cleaned_resources = [
        {
            key: value
            for key, value in resource.items()
            if key not in EXCLUDED_RESOURCE_FIELDS and value is not None
        }
        for resource in resources
    ]

    return dataset_dict, cleaned_resources


def publish_dataset_to_preckan(
    dataset_id: str,
    user_info: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Publish a dataset from local catalog to PRE-CKAN.

    This function fetches a dataset from the local catalog and creates
    a copy in PRE-CKAN with the same metadata and resources. If PRE-CKAN
    reports that the ``name`` is already in use (which happens when local
    CKAN and PRE-CKAN are pointed at the same instance), the publish is
    retried once with a timestamp suffix on both ``name`` and ``title``,
    so the publish keeps succeeding and the caller is informed via a
    warning message.

    Parameters
    ----------
    dataset_id : str
        The ID or name of the dataset to publish.
    user_info : Optional[Dict[str, Any]]
        User information for authorization.

    Returns
    -------
    Dict[str, Any]
        A dictionary with keys:
        - ``id``: The ID of the newly created dataset in PRE-CKAN.
        - ``name``: The final name stored in PRE-CKAN (may differ from
          the local one when a duplicate triggered an automatic rename).
        - ``title``: The final title stored in PRE-CKAN (suffixed with a
          timestamp when a duplicate caused an automatic rename).
        - ``warning``: ``None`` when the publish used the original name,
          or a human-readable message explaining the automatic rename.

    Raises
    ------
    ValueError
        If PRE-CKAN is not enabled or dataset not found.
    Exception
        For errors during dataset creation.
    """
    # Check if PRE-CKAN is enabled
    if not ckan_settings.pre_ckan_enabled:
        raise ValueError("PRE-CKAN is disabled and cannot be used.")

    # Get local repository
    local_repository = catalog_settings.local_catalog

    # Get PRE-CKAN repository
    preckan_repository = CKANRepository(ckan_settings.pre_ckan)

    # Fetch dataset from local catalog
    try:
        dataset = local_repository.package_show(id=dataset_id)
    except Exception as exc:
        raise ValueError(f"Dataset not found in local catalog: {str(exc)}")

    dataset_dict, cleaned_resources = build_preckan_payload(dataset, local_repository)

    # Create dataset in PRE-CKAN. If PRE-CKAN reports that the name (or
    # the derived URL) is already in use, retry once with a timestamp
    # suffix so the publish keeps succeeding and the caller is informed
    # via a warning. This mirrors the auto-rename behavior of POST
    # /dataset (see general_dataset.create_general_dataset).
    original_name = dataset_dict.get("name")
    original_title = dataset_dict.get("title")
    final_name = original_name
    final_title = original_title
    warning: Optional[str] = None
    try:
        new_dataset = preckan_repository.package_create(**dataset_dict)
        new_dataset_id = new_dataset["id"]
        logger.info(f"Dataset created in PRE-CKAN with ID: {new_dataset_id}")
    except Exception as exc:
        error_msg = str(exc)
        if (
            "That name is already in use" in error_msg
            or "That URL is already in use" in error_msg
        ):
            now = datetime.now()
            slug_suffix = now.strftime("%Y%m%d%H%M%S")
            human_suffix = now.strftime("%Y-%m-%d %H:%M:%S")
            final_name = f"{original_name}-{slug_suffix}"
            final_title = f"{original_title} ({human_suffix})"
            dataset_dict["name"] = final_name
            dataset_dict["title"] = final_title
            warning = (
                f"A dataset named '{original_name}' already exists in "
                f"PRE-CKAN. This dataset was published as '{final_name}' "
                f"with title '{final_title}'."
            )
            logger.info(
                f"Name '{original_name}' is taken in PRE-CKAN; retrying as "
                f"'{final_name}'."
            )
            try:
                new_dataset = preckan_repository.package_create(**dataset_dict)
                new_dataset_id = new_dataset["id"]
                logger.info(f"Dataset created in PRE-CKAN with ID: {new_dataset_id}")
            except Exception as retry_exc:
                raise _publish_failure(retry_exc, dataset_dict)
        elif "Organization does not exist" in error_msg:
            raise ValueError(
                f"Organization '{dataset_dict.get('owner_org')}' "
                "does not exist in PRE-CKAN. Create it first."
            )
        else:
            raise _publish_failure(exc, dataset_dict)

    # Mirror the submitted status on the local dataset so the originating
    # Endpoint can tell which of its datasets are already pending review.
    # A failure here must not undo the Pre-CKAN creation, so it is logged
    # and swallowed.
    try:
        local_repository.package_patch(
            id=dataset_id,
            extras=with_extra(
                _with_submitted_status(dataset.get("extras")),
                PRECKAN_ID_EXTRA,
                new_dataset_id,
            ),
        )
        logger.info(
            f"Local dataset '{dataset_id}' marked as submitted, "
            f"linked to PRE-CKAN {new_dataset_id}"
        )
    except Exception as exc:
        logger.warning(
            f"Failed to mark local dataset '{dataset_id}' as submitted: " f"{str(exc)}"
        )

    # Create resources in PRE-CKAN
    for resource in cleaned_resources:
        try:
            resource["package_id"] = new_dataset_id
            preckan_repository.resource_create(**resource)
            logger.info(
                f"Resource '{resource.get('name', 'unnamed')}' "
                f"created in PRE-CKAN dataset {new_dataset_id}"
            )
        except Exception as exc:
            logger.warning(
                f"Failed to create resource in PRE-CKAN: {str(exc)}. "
                "Continuing with remaining resources."
            )

    return {
        "id": new_dataset_id,
        "name": final_name,
        "title": final_title,
        "warning": warning,
    }
