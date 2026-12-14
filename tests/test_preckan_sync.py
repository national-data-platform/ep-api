# tests/test_preckan_sync.py
"""
Tests for keeping a published dataset's PRE-CKAN submission in step (#457).
"""

from unittest.mock import MagicMock, patch

import pytest

from api.services.dataset_services import preckan_sync
from api.services.dataset_services.preckan_sync import (
    APPROVED_ID_EXTRA,
    sync_with_preckan,
    withdraw_from_preckan,
)
from api.services.dataset_services.publish_dataset import (
    PRECKAN_ID_EXTRA,
    SUBMITTED_STATUS_EXTRA,
    publish_dataset_to_preckan,
)

MODULE = "api.services.dataset_services.preckan_sync"


def _local_dataset(extras=None, resources=None):
    return {
        "id": "local-id",
        "name": "my-dataset",
        "title": "My Dataset v2",
        "notes": "changed notes",
        "owner_org": "local-org-id",
        "state": "active",
        "metadata_modified": "2026-12-07T10:00:00",
        "extras": (
            extras
            if extras is not None
            else [
                {"key": "ndp_user_id", "value": "user-hash"},
                {"key": "status", "value": "submitted"},
                {"key": PRECKAN_ID_EXTRA, "value": "pre-id"},
            ]
        ),
        "resources": (
            resources
            if resources is not None
            else [
                {
                    "id": "r1",
                    "package_id": "local-id",
                    "name": "data.csv",
                    "url": "http://example.org/data.csv",
                    "format": "CSV",
                    "position": 0,
                }
            ]
        ),
    }


def _copy(state="active", extras=None):
    return {
        "id": "pre-id",
        "name": "my-dataset-20261207100000",
        "owner_org": "ep-org-id",
        "state": state,
        "extras": extras or [{"key": "status", "value": "submitted"}],
    }


@pytest.fixture
def env():
    """Local catalog and PRE-CKAN mocks wired into the module."""
    local = MagicMock(name="local")
    preckan = MagicMock(name="preckan")
    with (
        patch(f"{MODULE}.catalog_settings") as catalog,
        patch(f"{MODULE}.ckan_settings") as ckan,
        patch(f"{MODULE}.CKANRepository", return_value=preckan),
        patch("api.services.dataset_services.publish_dataset.ckan_settings", ckan),
    ):
        catalog.local_catalog = local
        ckan.pre_ckan_enabled = True
        ckan.pre_ckan_organization = "ep-org"
        ckan.pre_ckan_url = "https://staging.example.org/catalog2/"
        ckan.pre_ckan_api_key = "staging-key"
        ckan.pre_ckan_verify_ssl = False
        yield local, preckan


def _approved_copy(production_id="prod-id"):
    extras = [{"key": "approval_status", "value": "approved"}]
    if production_id:
        extras.append({"key": APPROVED_ID_EXTRA, "value": production_id})
    return _copy(state="deleted", extras=extras)


@pytest.fixture
def production():
    """The plugin's Endpoint routes on PRE-CKAN (ckanext-ndpcatalogadditions#6)."""
    with patch(f"{MODULE}.requests.post") as post:
        post.return_value = MagicMock(status_code=200, text="{}")
        yield post


@pytest.fixture
def no_local_write():
    with patch(
        "api.services.dataset_services.general_dataset.patch_general_dataset"
    ) as patch_local:
        yield patch_local


class TestApprovedDatasetsFollowInProduction:
    """#460: once approved, changes and deletes go to the production copy."""

    def test_update_goes_to_the_production_copy(self, env, production, no_local_write):
        local, preckan = env
        local.package_show.return_value = _local_dataset()
        preckan.package_show.return_value = _approved_copy()

        sync_with_preckan("my-dataset")

        preckan.package_update.assert_not_called()
        production.assert_called_once()
        url = production.call_args.args[0]
        kwargs = production.call_args.kwargs
        assert (
            url == "https://staging.example.org/catalog2/ndp/ep_update_approved_package"
        )
        assert kwargs["headers"] == {"Authorization": "staging-key"}
        assert kwargs["verify"] is False
        sent = kwargs["json"]
        assert sent["id"] == "prod-id"
        assert sent["title"] == "My Dataset v2"
        assert sent["notes"] == "changed notes"
        assert sent["resources"] == [
            {
                "name": "data.csv",
                "url": "http://example.org/data.csv",
                "format": "CSV",
            }
        ]
        assert all(e["key"] != PRECKAN_ID_EXTRA for e in sent["extras"])
        # The outcome is still recorded locally
        no_local_write.assert_called_once_with(
            dataset_id="local-id", extras={"status": "approved"}, repository=local
        )

    def test_approved_copy_without_production_id_is_not_sent(
        self, env, production, no_local_write
    ):
        # A plugin from before ckanext-ndpcatalogadditions#6: as in 1.4.0
        local, preckan = env
        local.package_show.return_value = _local_dataset()
        preckan.package_show.return_value = _approved_copy(production_id=None)

        sync_with_preckan("my-dataset")

        production.assert_not_called()
        no_local_write.assert_called_once()

    def test_rejected_copy_is_not_sent(self, env, production, no_local_write):
        local, preckan = env
        local.package_show.return_value = _local_dataset()
        preckan.package_show.return_value = _copy(
            state="deleted",
            extras=[
                {"key": "approval_status", "value": "rejected"},
                {"key": APPROVED_ID_EXTRA, "value": "prod-id"},
            ],
        )

        sync_with_preckan("my-dataset")

        production.assert_not_called()

    @pytest.mark.parametrize("status", [403, 404, 405, 500])
    def test_plugin_refusing_the_update_does_not_fail(
        self, env, production, no_local_write, status
    ):
        # 404/405: plugin without the route; 403: key that is not an Endpoint key
        local, preckan = env
        local.package_show.return_value = _local_dataset()
        preckan.package_show.return_value = _approved_copy()
        production.return_value = MagicMock(status_code=status, text="<html>")

        sync_with_preckan("my-dataset")  # no exception

        production.assert_called_once()

    def test_unreachable_plugin_does_not_fail(self, env, production, no_local_write):
        local, preckan = env
        local.package_show.return_value = _local_dataset()
        preckan.package_show.return_value = _approved_copy()
        production.side_effect = Exception("connection refused")

        sync_with_preckan("my-dataset")  # no exception

    def test_writes_to_preckan_directly_are_not_followed(self, env, production):
        sync_with_preckan("my-dataset", "pre_ckan")

        production.assert_not_called()

    def test_delete_goes_to_the_production_copy(self, env, production):
        _, preckan = env
        preckan.package_show.return_value = _approved_copy()

        withdraw_from_preckan(_local_dataset())

        preckan.ckan.action.package_delete.assert_not_called()
        production.assert_called_once()
        assert (
            production.call_args.args[0]
            == "https://staging.example.org/catalog2/ndp/ep_delete_approved_package"
        )
        assert production.call_args.kwargs["json"] == {"id": "prod-id"}
        assert production.call_args.kwargs["headers"] == {
            "Authorization": "staging-key"
        }

    def test_delete_without_production_id_is_not_sent(self, env, production):
        _, preckan = env
        preckan.package_show.return_value = _approved_copy(production_id=None)

        withdraw_from_preckan(_local_dataset())

        production.assert_not_called()

    def test_plugin_refusing_the_delete_does_not_fail(self, env, production):
        _, preckan = env
        preckan.package_show.return_value = _approved_copy()
        production.return_value = MagicMock(status_code=404, text="Not Found")

        withdraw_from_preckan(_local_dataset())  # no exception

    def test_unreachable_plugin_on_delete_does_not_fail(self, env, production):
        _, preckan = env
        preckan.package_show.return_value = _approved_copy()
        production.side_effect = Exception("connection refused")

        withdraw_from_preckan(_local_dataset())  # no exception

    def test_deletes_from_preckan_directly_are_not_followed(self, env, production):
        withdraw_from_preckan(_local_dataset(), "pre_ckan")

        production.assert_not_called()


class TestSyncWithPreckan:
    def test_pending_copy_gets_current_metadata_and_resources(self, env):
        local, preckan = env
        local.package_show.return_value = _local_dataset()
        preckan.package_show.return_value = _copy()

        sync_with_preckan("my-dataset")

        preckan.package_show.assert_called_once_with(id="pre-id")
        sent = preckan.package_update.call_args.kwargs
        # Same copy, same PRE-CKAN name and organization
        assert sent["id"] == "pre-id"
        assert sent["name"] == "my-dataset-20261207100000"
        assert sent["owner_org"] == "ep-org-id"
        # Current metadata
        assert sent["title"] == "My Dataset v2"
        assert sent["notes"] == "changed notes"
        # Still a submission; identity travels; the link stays local
        assert SUBMITTED_STATUS_EXTRA in sent["extras"]
        assert {"key": "ndp_user_id", "value": "user-hash"} in sent["extras"]
        assert all(e["key"] != PRECKAN_ID_EXTRA for e in sent["extras"])
        # Resources replaced, without CKAN-managed fields
        assert sent["resources"] == [
            {
                "name": "data.csv",
                "url": "http://example.org/data.csv",
                "format": "CSV",
            }
        ]
        for field in ("state", "metadata_modified"):
            assert field not in sent

    def test_removed_resource_is_not_sent(self, env):
        local, preckan = env
        local.package_show.return_value = _local_dataset(resources=[])
        preckan.package_show.return_value = _copy()

        sync_with_preckan("my-dataset")

        assert preckan.package_update.call_args.kwargs["resources"] == []

    def test_dataset_never_published_is_left_alone(self, env):
        local, preckan = env
        local.package_show.return_value = _local_dataset(extras=[])

        sync_with_preckan("my-dataset")

        preckan.package_show.assert_not_called()
        preckan.package_update.assert_not_called()

    @pytest.mark.parametrize("outcome", ["approved", "rejected"])
    def test_reviewed_copy_is_not_touched_and_outcome_recorded(self, env, outcome):
        local, preckan = env
        local.package_show.return_value = _local_dataset()
        preckan.package_show.return_value = _copy(
            state="deleted",
            extras=[{"key": "approval_status", "value": outcome}],
        )

        with patch(
            "api.services.dataset_services.general_dataset.patch_general_dataset"
        ) as patch_local:
            sync_with_preckan("my-dataset")

        preckan.package_update.assert_not_called()
        patch_local.assert_called_once_with(
            dataset_id="local-id", extras={"status": outcome}, repository=local
        )

    def test_outcome_already_recorded_is_not_written_again(self, env):
        local, preckan = env
        local.package_show.return_value = _local_dataset(
            extras=[
                {"key": "status", "value": "approved"},
                {"key": PRECKAN_ID_EXTRA, "value": "pre-id"},
            ]
        )
        preckan.package_show.return_value = _copy(
            state="deleted",
            extras=[{"key": "approval_status", "value": "approved"}],
        )

        with patch(
            "api.services.dataset_services.general_dataset.patch_general_dataset"
        ) as patch_local:
            sync_with_preckan("my-dataset")

        patch_local.assert_not_called()
        preckan.package_update.assert_not_called()

    def test_deleted_copy_without_outcome_is_left_alone(self, env):
        local, preckan = env
        local.package_show.return_value = _local_dataset()
        preckan.package_show.return_value = _copy(state="deleted", extras=[])

        with patch(
            "api.services.dataset_services.general_dataset.patch_general_dataset"
        ) as patch_local:
            sync_with_preckan("my-dataset")

        patch_local.assert_not_called()
        preckan.package_update.assert_not_called()

    def test_writes_to_preckan_directly_are_not_followed(self, env):
        local, preckan = env

        sync_with_preckan("my-dataset", "pre_ckan")

        local.package_show.assert_not_called()
        preckan.package_update.assert_not_called()

    def test_preckan_disabled_does_nothing(self, env):
        local, preckan = env
        preckan_sync.ckan_settings.pre_ckan_enabled = False

        sync_with_preckan("my-dataset")

        local.package_show.assert_not_called()

    def test_no_dataset_id_does_nothing(self, env):
        local, _ = env

        sync_with_preckan(None)

        local.package_show.assert_not_called()

    def test_unreadable_copy_does_not_fail(self, env):
        local, preckan = env
        local.package_show.return_value = _local_dataset()
        preckan.package_show.side_effect = Exception("NotFound")

        sync_with_preckan("my-dataset")

        preckan.package_update.assert_not_called()

    def test_update_failure_does_not_fail_the_request(self, env):
        local, preckan = env
        local.package_show.return_value = _local_dataset()
        preckan.package_show.return_value = _copy()
        preckan.package_update.side_effect = Exception("NotAuthorized")

        sync_with_preckan("my-dataset")  # no exception

    def test_local_failure_does_not_fail_the_request(self, env):
        local, preckan = env
        local.package_show.side_effect = Exception("down")

        sync_with_preckan("my-dataset")  # no exception

        preckan.package_update.assert_not_called()


class TestWithdrawFromPreckan:
    def test_pending_copy_is_soft_deleted(self, env):
        _, preckan = env
        preckan.package_show.return_value = _copy()

        withdraw_from_preckan(_local_dataset())

        preckan.ckan.action.package_delete.assert_called_once_with(id="pre-id")
        # Not a purge: the staging key is not a sysadmin
        preckan.package_delete.assert_not_called()

    def test_reviewed_copy_is_left_alone(self, env):
        _, preckan = env
        preckan.package_show.return_value = _copy(
            state="deleted",
            extras=[{"key": "approval_status", "value": "approved"}],
        )

        withdraw_from_preckan(_local_dataset())

        preckan.ckan.action.package_delete.assert_not_called()

    def test_dataset_never_published_is_left_alone(self, env):
        _, preckan = env

        withdraw_from_preckan(_local_dataset(extras=[]))

        preckan.package_show.assert_not_called()

    def test_unread_dataset_is_left_alone(self, env):
        _, preckan = env

        withdraw_from_preckan(None)

        preckan.package_show.assert_not_called()

    def test_deletes_from_preckan_directly_are_not_followed(self, env):
        _, preckan = env

        withdraw_from_preckan(_local_dataset(), "pre_ckan")

        preckan.package_show.assert_not_called()

    def test_failure_does_not_fail_the_request(self, env):
        _, preckan = env
        preckan.package_show.return_value = _copy()
        preckan.ckan.action.package_delete.side_effect = Exception("down")

        withdraw_from_preckan(_local_dataset())  # no exception


class TestPublishStoresTheLink:
    @patch("api.services.dataset_services.publish_dataset.CKANRepository")
    @patch("api.services.dataset_services.publish_dataset.ckan_settings")
    @patch("api.services.dataset_services.publish_dataset.catalog_settings")
    def test_publish_records_preckan_id_locally(
        self, mock_catalog_settings, mock_ckan_settings, mock_repo_cls
    ):
        mock_ckan_settings.pre_ckan_enabled = True
        mock_ckan_settings.pre_ckan_organization = "ep-org"
        local = MagicMock()
        local.package_show.return_value = _local_dataset(
            extras=[{"key": "ndp_user_id", "value": "user-hash"}]
        )
        mock_catalog_settings.local_catalog = local
        preckan = MagicMock()
        preckan.package_create.return_value = {"id": "pre-id"}
        mock_repo_cls.return_value = preckan

        publish_dataset_to_preckan(dataset_id="my-dataset")

        local_extras = local.package_patch.call_args.kwargs["extras"]
        assert {"key": PRECKAN_ID_EXTRA, "value": "pre-id"} in local_extras
        assert SUBMITTED_STATUS_EXTRA in local_extras

    @patch("api.services.dataset_services.publish_dataset.CKANRepository")
    @patch("api.services.dataset_services.publish_dataset.ckan_settings")
    @patch("api.services.dataset_services.publish_dataset.catalog_settings")
    def test_republish_replaces_the_link_and_does_not_send_it(
        self, mock_catalog_settings, mock_ckan_settings, mock_repo_cls
    ):
        mock_ckan_settings.pre_ckan_enabled = True
        mock_ckan_settings.pre_ckan_organization = "ep-org"
        local = MagicMock()
        local.package_show.return_value = _local_dataset()  # has old link
        mock_catalog_settings.local_catalog = local
        preckan = MagicMock()
        preckan.package_create.return_value = {"id": "new-pre-id"}
        mock_repo_cls.return_value = preckan

        publish_dataset_to_preckan(dataset_id="my-dataset")

        sent = preckan.package_create.call_args.kwargs["extras"]
        assert all(e["key"] != PRECKAN_ID_EXTRA for e in sent)
        links = [
            e
            for e in local.package_patch.call_args.kwargs["extras"]
            if e["key"] == PRECKAN_ID_EXTRA
        ]
        assert links == [{"key": PRECKAN_ID_EXTRA, "value": "new-pre-id"}]


UPDATE_MODULES = [
    "put_general_dataset",
    "patch_general_dataset",
    "put_kafka",
    "patch_kafka",
    "put_s3",
    "patch_s3",
    "put_url",
    "patch_url",
    "put_service",
    "patch_service",
    "patch_resource",
]


@pytest.fixture
def client():
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from api.routes.delete_routes import router as delete_router
    from api.routes.resource_routes.resource_by_id import router as resource_router
    from api.routes.update_routes import router as update_router
    from api.services.auth_services import ep_editor_gate

    app = FastAPI()
    for router in (update_router, delete_router, resource_router):
        app.include_router(router)
    app.dependency_overrides[ep_editor_gate] = lambda: {
        "username": "tester",
        "roles": ["admin"],
    }
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def followed():
    """Record each route's call into the PRE-CKAN sync instead of making it."""
    calls = []

    async def no_affinities(*args, **kwargs):
        return None

    patches = []
    for name in UPDATE_MODULES:
        module = f"api.routes.update_routes.{name}"
        patches.append(
            patch(
                f"{module}.sync_with_preckan",
                lambda dataset_id, server="local": calls.append(
                    ("sync", dataset_id, server)
                ),
            )
        )
        if name != "patch_resource":
            patches.append(patch(f"{module}.sync_with_affinities", no_affinities))
    for module in (
        "api.routes.resource_routes.resource_by_id",
        "api.routes.delete_routes.delete_resource_from_dataset",
    ):
        patches.append(
            patch(
                f"{module}.sync_with_preckan",
                lambda dataset_id, server="local": calls.append(
                    ("sync", dataset_id, server)
                ),
            )
        )
    for module in (
        "api.routes.delete_routes.delete_dataset",
        "api.routes.delete_routes.delete_organization_route",
    ):
        patches.append(
            patch(
                f"{module}.withdraw_from_preckan",
                lambda dataset, server="local": calls.append(
                    ("withdraw", dataset and dataset["id"], server)
                ),
            )
        )
        patches.append(patch(f"{module}.forget_in_affinities", no_affinities))
    for p in patches:
        p.start()
    yield calls
    for p in patches:
        p.stop()


@pytest.mark.parametrize(
    "method, path, service, body",
    [
        (
            "put",
            "/dataset/id-1",
            "put_general_dataset.update_general_dataset",
            {"name": "n", "title": "T", "owner_org": "org-a"},
        ),
        (
            "patch",
            "/dataset/id-1",
            "patch_general_dataset.patch_general_dataset",
            {"title": "T"},
        ),
        (
            "patch",
            "/kafka/id-1",
            "patch_kafka.kafka_services.patch_kafka",
            {"dataset_title": "T"},
        ),
        ("patch", "/s3/id-1", "patch_s3.patch_s3", {"resource_title": "T"}),
        ("patch", "/url/id-1", "patch_url.patch_url", {"resource_title": "T"}),
        (
            "patch",
            "/services/id-1",
            "patch_service.patch_service",
            {"service_title": "T"},
        ),
    ],
)
def test_dataset_updates_follow_the_submission(
    client, followed, method, path, service, body
):
    target = f"api.routes.update_routes.{service}"
    result = {"id": "id-1"} if service.startswith("patch_url") else "id-1"
    with patch(target, return_value=result):
        response = getattr(client, method)(path, json=body)

    assert response.status_code == 200, response.text
    assert followed == [("sync", "id-1", "local")]


def test_a_write_to_preckan_directly_is_passed_as_such(client, followed):
    target = "api.routes.update_routes.patch_general_dataset.patch_general_dataset"
    with (
        patch("api.routes.update_routes.patch_general_dataset.ckan_settings") as ckan,
        patch("api.routes.update_routes.patch_general_dataset.CKANRepository"),
        patch(target, return_value="id-1"),
    ):
        ckan.pre_ckan_enabled = True
        response = client.patch(
            "/dataset/id-1", params={"server": "pre_ckan"}, json={"title": "T"}
        )

    assert response.status_code == 200, response.text
    assert followed == [("sync", "id-1", "pre_ckan")]


def test_a_failed_update_is_not_followed(client, followed):
    target = "api.routes.update_routes.patch_general_dataset.patch_general_dataset"
    with patch(target, return_value=None):
        response = client.patch("/dataset/id-1", json={"title": "T"})

    assert response.status_code == 404
    assert followed == []


def test_resource_changes_follow_the_submission(client, followed):
    with patch(
        "api.routes.update_routes.patch_resource.dataset_services.patch_resource",
        return_value={"id": "r1", "package_id": "id-1"},
    ):
        nested = client.patch("/dataset/ds-1/resource/r1", json={"name": "x"})
    with patch(
        "api.routes.resource_routes.resource_by_id.dataset_services.patch_resource",
        return_value={"id": "r1", "package_id": "id-1"},
    ):
        by_id = client.patch("/resource/r1", json={"name": "x"})
    with patch(
        "api.routes.delete_routes.delete_resource_from_dataset."
        "dataset_services.delete_resource"
    ):
        removed = client.delete("/dataset/ds-1/resource/r1")

    assert nested.status_code == 200, nested.text
    assert by_id.status_code == 200, by_id.text
    assert removed.status_code == 200, removed.text
    assert followed == [
        ("sync", "ds-1", "local"),
        ("sync", "id-1", "local"),
        ("sync", "ds-1", "local"),
    ]


def test_deletes_withdraw_the_submission(client, followed):
    dataset = {"id": "id-ds", "extras": []}
    with (
        patch(
            "api.routes.delete_routes.delete_dataset.fetch_dataset",
            return_value=dataset,
        ),
        patch(
            "api.routes.delete_routes.delete_dataset.dataset_services.delete_dataset"
        ),
    ):
        by_id = client.delete("/resource", params={"resource_id": "id-ds"})
        by_name = client.delete("/resource/ds")
    with patch(
        "api.routes.delete_routes.delete_organization_route."
        "organization_services.delete_organization",
        return_value=[{"id": "a"}, {"id": "b"}],
    ):
        org = client.delete("/organization/org-a")

    assert by_id.status_code == 200 and by_name.status_code == 200
    assert org.status_code == 200, org.text
    assert followed == [
        ("withdraw", "id-ds", "local"),
        ("withdraw", "id-ds", "local"),
        ("withdraw", "a", "local"),
        ("withdraw", "b", "local"),
    ]
