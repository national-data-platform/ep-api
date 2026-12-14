# Publishing a dataset

Where a dataset goes, who is asked for permission along the way, and which
switch stops it. Drawn against an Endpoint with everything switched on — a
local catalog and the staging catalog both configured — with each gate marked,
so the same picture explains an Endpoint where one of them is off.

The usual path is: a dataset is **registered** in the local catalog,
**promoted** from there to the staging catalog for review, and the **global**
catalog is read-only: nothing is ever published to it from an Endpoint. A
dataset can also be written to the staging catalog directly, without a local
copy (`POST /dataset?server=pre_ckan`, below).

## The sequence

```mermaid
sequenceDiagram
    autonumber
    actor User
    participant EP as Endpoint API
    participant AAI as Authentication service
    participant Local as Local catalog<br/>(MongoDB or CKAN)
    participant Pre as Staging catalog<br/>(CKAN)
    participant Global as Global catalog<br/>(CKAN, read-only)

    rect rgb(245, 245, 245)
    Note over User,Local: Registering — the dataset is created in the local catalog
    User->>EP: POST /dataset + Bearer token
    Note over EP: Route mounted only when a local catalog exists<br/>and CKAN_LOCAL_ENABLED is True — otherwise 404
    EP->>AAI: validate the token
    AAI-->>EP: identity, groups and roles
    Note over EP: Keycloak decides editor-area on OIDC_SERVICE_CLIENT_ID<br/>(editor or admin of the Endpoint's group) — otherwise 403
    EP->>Local: package_create
    Local-->>EP: dataset id
    Note over EP,Local: A name already taken is retried once with a<br/>timestamp suffix, and the caller is told
    EP-->>User: 201 with the id
    end

    rect rgb(238, 242, 248)
    Note over User,Pre: Promoting — a copy goes to the staging catalog for review
    User->>EP: POST /dataset/{id}/publish + Bearer token
    EP->>AAI: validate the token
    AAI-->>EP: identity, groups and roles
    Note over EP: Same write gate as above — otherwise 403
    Note over EP: Only then: PRE_CKAN_ENABLED must be True —<br/>otherwise 400, "PRE-CKAN is disabled and cannot be used"
    EP->>Local: package_show — read the dataset back
    alt not in the local catalog
        Local-->>EP: not found
        EP-->>User: 404 — Dataset not found in local catalog
    end
    Local-->>EP: metadata and resources
    Note over EP: System fields dropped. owner_org becomes<br/>PRE_CKAN_ORGANIZATION when set, otherwise the<br/>organization's name is resolved from the local catalog
    EP->>Pre: package_create, marked "status: submitted"
    alt the name is already taken there
        Pre-->>EP: "That name is already in use"
        EP->>Pre: retry once with a timestamp suffix
        Pre-->>EP: created, under the new name
    else the organization does not exist there
        Pre-->>EP: "Organization does not exist"
        EP-->>User: 400 — create it in the staging catalog first
    else the staging catalog refuses the write
        Pre-->>EP: not authorized / validation error / other failure
        EP-->>User: 403 / 400 / 502
    end
    Pre-->>EP: dataset id
    EP->>Local: mark the local copy "status: submitted"<br/>and store the staging id as "ndp_preckan_id"
    Note over EP,Local: A failure here is logged and swallowed:<br/>it must not undo the copy already created
    EP->>Pre: resource_create, once per resource
    Note over EP,Pre: A resource that fails is logged and skipped
    EP-->>User: 201, with a warning if it was renamed
    end

    rect rgb(245, 245, 245)
    Note over User,Global: The global catalog is read-only
    User->>EP: GET /search?server=global
    EP->>Global: package_search
    Global-->>EP: results
    EP-->>User: 200
    Note over EP,Global: There is no route that writes here. Datasets reach<br/>the platform by being reviewed in staging, not by<br/>being pushed from an Endpoint
    end
```

## After publishing: the submission follows the dataset

The local dataset keeps the id of its staging copy in the `ndp_preckan_id`
extra, and every later change made to the local catalog follows it there
(issue #457). The rule is the one used for Affinities: the submission
follows the dataset.

| Local change | Staging copy still waiting for review | Staging copy approved, with `approved_package_id` | Staging copy rejected, or approved without `approved_package_id` |
|---|---|---|---|
| `PUT`/`PATCH` of the dataset (`/dataset`, `/url`, `/s3`, `/kafka`, `/services`) | Replaced with the current metadata and resources (`package_update`). It keeps its staging name, which can differ from the local one after a rename, its organization, and `status: submitted` | The production copy gets the current metadata and resources, through the plugin's `POST /ndp/ep_update_approved_package`. It keeps its production name, organization and creator. The local `status` extra becomes `approved` | Left alone. The local `status` extra becomes `approved` or `rejected` |
| `PATCH` or `DELETE` of one of its resources | Same: the resources are replaced with the current list | Same | Same |
| `DELETE` of the dataset, or of its organization with `cascade` | Withdrawn: soft-deleted (`package_delete`), so it can no longer be approved | The production copy is soft-deleted, through `POST /ndp/ep_delete_approved_package` | Left alone |

How the review shows up: the NDP catalog plugin approves a submission by
creating a **new** dataset in production. Then it marks the staging copy
`approval_status: approved` and deletes it. A rejection marks it `rejected`
and deletes it. A copy that is no longer active is therefore no longer the
Endpoint's to change.

The production copy has a new id. A plugin with
national-data-platform/ckanext-ndpcatalogadditions#6 also stores that id on
the staging copy, in the `approved_package_id` extra, and has two routes for
the Endpoint: `/ndp/ep_update_approved_package` and
`/ndp/ep_delete_approved_package`. Both take the Endpoint's staging key as is
in `Authorization`, and act only on datasets of the Endpoint's own production
organization (issue #460).

A copy approved by a plugin without that change has no `approved_package_id`,
so production is left as it is. The same happens when a route answers with an
error: a CKAN without the routes answers 404 or 405, and a key that is not a
per-Endpoint key (from before ckanext-ndpcatalogadditions#4) gets 403. The
answer is logged. See [compatibility-shims.md](../compatibility-shims.md).

None of this fails the request. A problem reaching the staging catalog is
logged and the local change stands. Datasets published before this existed
have no `ndp_preckan_id`, and are not followed until they are published again.
Writes made with `?server=pre_ckan` are not followed: they already are the
staging copy.

## Writing straight to the staging catalog

`POST /dataset?server=pre_ckan` creates the dataset in the staging catalog
instead of the local one, with the same write gate (Keycloak's
`editor-area`). It does not create a local
copy, does not add `status: submitted` and does not apply
`PRE_CKAN_ORGANIZATION`: `owner_org` is sent as given. With
`PRE_CKAN_ENABLED=False` it answers 400. The route is part of the registration
routes, so it exists only on an Endpoint with a local catalog, like
`/publish`. The other registration, update and delete routes take the same
`server=pre_ckan` parameter.

## What stops it, and how you can tell

Each of these fails differently on purpose — the status code says which switch
is closed. The authentication and write gate runs before any of the
staging-catalog checks.

| Configuration or situation | Registering locally | Promoting to staging |
|---|---|---|
| Everything on | Works | Works |
| `PRE_CKAN_ENABLED=False` | Works | **400** — "PRE-CKAN is disabled and cannot be used" |
| `CKAN_LOCAL_ENABLED=False` | **404** — the route is not mounted | **404** — same |
| `LOCAL_CATALOG_BACKEND=none` | **404** — nothing to write to | **404** |
| Token refused by the authentication service | **401** when it answers 400, 401, 403, or 200 with an `error`; **502** for any other status | same |
| Keycloak refuses `editor-area` (not an editor or admin of the Endpoint's group), or no `OIDC_SERVICE_CLIENT_ID` | **403** | **403** |
| Dataset id or name not in the local catalog | — | **404** — "Dataset not found in local catalog" |
| `owner_org` does not exist in the staging catalog | — | **400** — create it there first |
| Staging catalog refuses the credentials (`NotAuthorized`) | — | **403** |
| Staging catalog rejects the payload (`ValidationError`) | — | **400** |
| Any other staging-catalog failure | — | **502** |

The two route-level 404s surprise people: the routes are *absent* rather than
answering an error, so they do not appear in `/docs` either. That is
deliberate — an Endpoint should not advertise operations it cannot perform —
but it means a call gets the same answer as a typo in the path.

## What each install produces

The installer decides these switches for you:

| Install | Local catalog | Staging |
|---|---|---|
| No catalog, no registration | Nothing to register into — the routes are absent | Off: no URL, no credentials |
| No catalog, registered | Same | Configured, but unreachable through the absent routes |
| MongoDB or CKAN, no registration | Works | Off — the credentials come from a registration |
| MongoDB or CKAN, registered | Works | Works, with the token the registration minted |

The staging catalog's URL and API token are not something to fill in by hand:
the Federation mints that token during registration, using the operator's own
access token. An Endpoint that never registered has no way to obtain one.

`PRE_CKAN_ORGANIZATION` overrides the `owner_org` of everything promoted. The
installer sets it on a registered install to `ep-<config-id>`, the
organization the staging token was minted for, and checks with the staging
catalog that the token may write there. Left empty, a promoted dataset keeps
its own organization, resolved to its name, and the staging catalog refuses
the write unless the credentials own that organization.

## Related

- [Installing a standalone Endpoint with no catalog](installing-standalone-no-catalog.md)
- [Installing an Endpoint registered with the Federation](installing-registered-no-catalog.md)
- [Roles and permissions](../roles-and-permissions.md) — who counts as a writer
- [Configuration reference](../configuration.md) — every switch named above
