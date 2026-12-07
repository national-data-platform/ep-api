# api/routes/delete_routes/delete_organization_route.py

from typing import Any, Dict, Literal

from fastapi import APIRouter, Depends, HTTPException, Query

from api.config import catalog_settings, ckan_settings
from api.repositories import CKANRepository
from api.services import organization_services
from api.services.affinities_services.sync import forget_in_affinities
from api.services.auth_services import ep_editor_gate
from api.services.dataset_services.preckan_sync import withdraw_from_preckan

router = APIRouter()


@router.delete(
    "/organization/{organization_name}",
    response_model=dict,
    summary="Delete an organization",
    description=(
        "Delete an organization from CKAN by its name, including "
        "all associated datasets and resources."
    ),
    responses={
        200: {
            "description": "Organization deleted successfully",
            "content": {
                "application/json": {
                    "example": {"message": "Organization deleted successfully"}
                }
            },
        },
        400: {
            "description": "Bad Request",
            "content": {
                "application/json": {
                    "example": {"detail": "Error message explaining the bad request"}
                }
            },
        },
        404: {
            "description": "Not Found",
            "content": {
                "application/json": {"example": {"detail": "Organization not found"}}
            },
        },
    },
)
async def delete_organization(
    organization_name: str,
    server: Literal["local"] = Query(
        "local", description="Choose 'local'. Defaults to 'local'."
    ),
    cascade: bool = Query(
        True,
        description=(
            "When true (default, legacy behavior), every dataset owned "
            "by the organization is deleted before the organization "
            "itself. When false, the call refuses to delete an "
            "organization that still has datasets inside, so the caller "
            "can clean them up explicitly before retrying."
        ),
    ),
    _: Dict[str, Any] = Depends(ep_editor_gate),
):
    """
    Endpoint to delete an organization in CKAN by its name.

    If ?server=pre_ckan is used, it will delete from the pre-CKAN instance
    if enabled. Returns a 400 error if pre_ckan is disabled or missing a
    valid scheme. Raises a 404 if the organization does not exist. With
    ?cascade=false, returns a 409 when the organization still has
    datasets owned by it.
    """
    try:
        repository = None
        if server == "pre_ckan":
            if not ckan_settings.pre_ckan_enabled:
                raise HTTPException(
                    status_code=400, detail="Pre-CKAN is disabled and cannot be used."
                )
            repository = CKANRepository(ckan_settings.pre_ckan)

        deleted = organization_services.delete_organization(
            organization_name=organization_name,
            repository=repository,
            cascade=cascade,
        )
        # The cascade deleted these datasets too (#279)
        for dataset in deleted or []:
            await forget_in_affinities(
                {"organization": {"name": organization_name}, **dataset}
            )
            # and their pending PRE-CKAN submissions are withdrawn (#457)
            withdraw_from_preckan(dataset, server)
        return {"message": "Organization deleted successfully"}

    except Exception as e:
        error_msg = str(e)
        if "Organization not found" in error_msg:
            raise HTTPException(status_code=404, detail="Organization not found")
        if "still has" in error_msg.lower() and "dataset" in error_msg.lower():
            # 409 Conflict — the org cannot be deleted in its current
            # state. The error string is small and machine-readable so
            # UI callers can map it to a friendly message.
            raise HTTPException(status_code=409, detail=error_msg)
        if "No scheme supplied" in error_msg:
            raise HTTPException(
                status_code=400,
                detail="Pre-CKAN server is not configured or unreachable.",
            )
        raise HTTPException(status_code=400, detail=error_msg)
