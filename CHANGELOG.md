# Changelog

All notable changes to the NDP-EP API project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [1.8.0] - 2026-12-17

### Added
- **The installer turns on "Sign in through NDP"** (#219). An Endpoint registered with the Federation already has its own Keycloak client, which users of CILogon, ORCID and the realm's other providers can sign in with, but turning the button on meant editing `OIDC_ENABLED` and `OIDC_REDIRECT_URI` in `.env` by hand. An interactive run now asks whether to offer it (yes by default) and the callback URL users' browsers reach, `http://<host-ip>:<ep-api-port>/ui/auth/callback` by default. Unattended: `--ndp-sign-in`, `--ndp-sign-in-redirect-uri <url>`, `--no-ndp-sign-in`. The choice and the URL are remembered, and an Endpoint that turned sign-in on by hand keeps it on a re-run. Without the registration's own client and its secret it stays off, with a warning. Checked on the test platform: a client created by the test Federation signs a user in through idp-test and the Endpoint gives them their role.

## [1.7.1] - 2026-12-17

### Fixed
- **The CKAN the installer sets up no longer gets a VPN address** (#456). `CKAN_SITE_URL` defaulted to `https://<source address of the default route>:<https port>`. On a machine whose default route goes through a VPN (seen with the University of Utah VPN, 10.128.x.x), that is the VPN's address, so CKAN, and the Endpoint that reaches it, stopped answering when the VPN disconnected. When the default route goes through a VPN or tunnel interface (`tun*`, `tap*`, `wg*`, `wt*` (NetBird), `ppp*`, `tailscale*`, `zt*` and others), the installer now uses the address of the host's own network instead, and says so. If the host has no other address, it keeps the VPN address and warns. `--ckan-site-url` still overrides it. An Endpoint installed on a VPN gets the new address the next time the installer installs its CKAN, or by setting `--ckan-site-url`.

## [1.7.0] - 2026-12-17

### Removed
- **Role decisions for Endpoint clients without gates** (#441). Releases 1.0.0 to 1.6.0 let a Keycloak client created by Federation 1.x, which has no `admin-area`/`editor-area`/`viewer-area` gates, decide from the user's realm roles and groups (`ndp_admin`, `group:<group>:<level>`, `GROUP_NAMES`, group membership), the compatibility shim of #433. That code is gone, for when every client has been adopted (the Federation's `batch_adopt_clients.py`): on a client without gates every request is refused with `403`, and the log says once that the client `has no permission gates` and has to be adopted (the AAI's `tools/adopt_client.py`). `api/services/auth_services/legacy_roles.py` and its tests are removed; `tests/test_client_without_gates.py` covers the new behavior. `docs/roles-and-permissions.md`, `docs/upgrading-to-1.0.md` and `docs/compatibility-shims.md` updated.

### Changed
- **A re-run of the installer updates an older NetBird client.** A connected client older than the release pinned in `install/netbird.sha256` is updated, through apt where the NetBird repository offers the pinned version and from the checksum-verified release otherwise. If it does not reconnect within 60 s (`EP_NETBIRD_RECONNECT_SECONDS`), the previous client is put back. It never stops the installation.
- **Connected Endpoints follow the NetBird release NDP supports.** The installer sets up `ndp-netbird-update.timer` (twice a month, random time of day), which runs `install/netbird-update.sh` as root: it reads `install/netbird.sha256` from main and updates an older client the same way a re-run does. `--no-netbird-updates` removes it, and is remembered. The client functions moved to `install/netbird.sh`, shared by both.
- **A weekly workflow proposes NetBird pin bumps** (`.github/workflows/netbird-pin.yml`, `scripts/bump_netbird_pin.py`). When NetBird has a newer release, it pushes a branch that raises the pin, with checksums checked against the downloaded files, and opens an issue with the link to open its pull request (the organization does not let workflows open pull requests). Merging it moves every Endpoint to that release, so test it on a dev host first.
- **The pinned NetBird client is now 0.85.1** (was 0.81.3). It was tested against NDP's NetBird server (0.84.1) by updating a connected host from 0.81.3.

### Fixed
- **Seeing a NetBird 0.85 connection.** From 0.85 the client hides the management connection from callers that are not root ("the connection belongs to another user"), so the installer took a connected machine for one that is not. It now asks again through `sudo -n`, which never prompts, when the answer without sudo shows no connection.

## [1.6.0] - 2026-12-14

### Added
- **Approved datasets follow in production** (#460). When the staging copy of a published dataset has been approved and names its production dataset in the `approved_package_id` extra, a local update of the dataset or of one of its resources goes to the production copy through the catalog plugin's `POST /ndp/ep_update_approved_package`. A local delete, of the dataset or of its organization with `cascade`, goes through `POST /ndp/ep_delete_approved_package`. Both use the staging key. The local `status` extra still becomes `approved`. Needs national-data-platform/ckanext-ndpcatalogadditions#6 on the catalog, and #4 for per-Endpoint keys. With an older plugin, the copy has no `approved_package_id` or the routes answer with an error (404 or 405 without them, 403 for a key that is not per-Endpoint): production is left as it is, as in 1.4.0, and the answer is logged (docs/compatibility-shims.md). Never fails the request.

## [1.5.0] - 2026-12-08

### Removed
- **Username and password sign-in** (#459). NDP users sign in through CILogon and have no password of their own, and the AAI removed `<KEYCLOAK_URL>/api/user/login`, which the Endpoint forwarded credentials to, so password sign-in could no longer sign anyone in.
  - **API:** `POST /user/login` and its form-encoded alias `POST /token` are removed and now answer 404. Clients that sign in with a username and password, such as `ndp-ep`'s `APIClient(username=..., password=...)`, must pass an access token instead. `POST /user/oidc/token` is unchanged.
  - **UI:** the login screen offers the access-token field, plus the identity-provider button where `OIDC_ENABLED` is set. The username/password form, the unused `LoginModal` component and `authAPI.login` are removed.

## [1.4.0] - 2026-12-07

### Added
- **A published dataset's PRE-CKAN submission follows the local dataset** (#457). Publishing now stores the staging id on the local dataset (`ndp_preckan_id` extra). While the submission waits for review, every local update of the dataset or of one of its resources replaces it with the current metadata and resources: it keeps its staging name and organization and stays `status=submitted`. Deleting the local dataset, or its organization with `cascade`, withdraws it with a soft delete, which the Endpoint's staging key is allowed to do. Once the submission has been reviewed it is left alone, and the local `status` extra is set to `approved` or `rejected`. Nothing here fails the request: errors are logged.
- Not covered: the production copy of an approved dataset. Changing it from the Endpoint needs a change in the NDP catalog plugin. Datasets published before 1.4.0 are followed only after they are published again.

## [1.3.2] - 2026-12-03

### Fixed
- **A reinstall keeps the right CKAN port in `SEARCH_CKAN_URL`** (#454). Re-running the installer reuses the CKAN it installed earlier, but proposes a free CKAN port, and the running CKAN already holds its own, so a different one is proposed (8444 instead of 8443). `SEARCH_CKAN_URL` was built from the proposed port, so the Federation was given a CKAN address on which nothing listens. When the CKAN is reused, its https port is now read from the CKAN checkout's `.env` (`NGINX_SSLPORT_HOST`). Endpoints affected get it on their next run of the installer, or by fixing `SEARCH_CKAN_URL` in `.env`.

## [1.3.1] - 2026-12-02

### Fixed
- **The search engine is given a CKAN address that answers** (#451). The installer wrote `SEARCH_CKAN_URL` as `http://<NetBird IP>:<CKAN app port>`, but the CKAN stack it installs publishes only its nginx https port, so the search engine could not reach the CKAN (seen in a real install from the test portal). It is now `https://<NetBird IP>:<CKAN https port>`; the certificate is self-signed, so the search engine has to skip certificate checks, as the Endpoint does (`CKAN_VERIFY_SSL=False`). Endpoints installed with 1.3.0 get it on their next run of the installer, or by setting `SEARCH_CKAN_URL` in `.env`.

## [1.3.0] - 2026-12-02

### Added
- **The Endpoint hands its CKAN to the NDP search engine** (#451). With every metrics report, public or not, it sends its CKAN URL and `CKAN_API_KEY` to the Federation (`PUT /ep/<FEDERATION_CONFIG_ID>/catalog-access`, Federation 2.3.0 or later), signed in as its own client (`OIDC_SERVICE_CLIENT_ID`). The search engine uses them to list the Endpoint's private datasets for its members. Not through the metrics, which are not authenticated. New settings `FEDERATION_CONFIG_ID` and `SEARCH_CKAN_URL`; nothing is sent while a setting is missing, and an older Federation is logged once. The key is never logged.
- **The installer writes those settings** (#451): `FEDERATION_CONFIG_ID` with `--config-id`, and `SEARCH_CKAN_URL` as `http://<NetBird IP>:<CKAN app port>` for the CKAN it installs, or from the new `--search-ckan-url`. It warns that the key is handed over.
- **IMPORTANT:** the key is an admin key of the Endpoint's CKAN; whoever holds the search engine's client, or reads the Federation's database, can change that catalog. Leave `SEARCH_CKAN_URL` empty to hand nothing over.

## [1.2.0] - 2026-12-01

### Changed
- **CKAN is created with the admin username and password registered in the Federation** (#449). Registering from the installer with a CKAN it installs asks for them, with a prominent warning, and sends them to the Federation, which keeps them so they can be recovered later; a blank password is generated, and that one is sent. With `--config-id`, CKAN is created with the configuration's `ckan_name` and `ckan_password` unless `--ckan-sysadmin` or `--ckan-password` are given; a password shorter than CKAN's 8 characters is not used. **The password is stored in the Federation: never use one used anywhere else.**

## [1.1.2] - 2026-12-01

### Fixed
- **The CKAN status check no longer writes the CKAN API key to the log** (#447). It logs only whether the key is set.

## [1.1.1] - 2026-11-30

### Fixed
- **Interactive installs keep the yes/no options given on the command line** (#443). "Enable access requests?" always offered no, so `install.sh --access-requests` answered with Enter installed the Endpoint without access requests and without the MongoDB they need. The S3 questions did the same with `--s3`, `--s3-endpoint`, `--s3-access-key`, `--s3-secret-key` and `--s3-secure`. Each question now offers what its option, or the remembered settings, said.
- **With the test Federation, the installer says where to get a test token** (#443). The access-token hint and the error for a rejected token named `https://nationaldataplatform.org/`, whose tokens the test Federation does not accept. With `--env test` (or the test Federation's URL) they name `https://ndp-test.sdsc.edu/`, which signs in with `idp-test.nationaldataplatform.org`.

## [1.1.0] - 2026-11-20

### Added
- **NDP sign-in with the Endpoint's own client** (#436). With `OIDC_ENABLED=True` and the new `OIDC_REDIRECT_URI`, the login button signs in with `OIDC_SERVICE_CLIENT_ID`; the new `POST /user/oidc/token` redeems the code with its secret, for that address only. Works over plain http.

### Removed
- **Sign-in with a separate public client.** `OIDC_CLIENT_ID` and `OIDC_ISSUER` are ignored; NDP has no public client an Endpoint can use.

### Tests
- **The last two test files of #260 run again.** Both had stayed disabled because they no longer passed.
  - `tests/test_update_kafka_datasource.py` (14 tests): it patched a `ckan_settings` the Kafka update service no longer has. It now patches the configured local catalog (`catalog_settings.local_catalog`) the service writes to.
  - `tests/test_pelican_routes_http.py` (20 tests, formerly `test_pelican_routes.py.disabled`): it called the Pelican routes through `api.main`, where they now need a permission gate and are mounted only with `PELICAN_ENABLED`. The routes are now mounted on a bare app with the gates passed, so the file covers what each route does. Who may call them stays in `tests/test_pelican_routes.py`.

## [1.0.2] - 2026-11-20

### Changed
- **`install.sh --env test` uses `https://test.federation.ndp.utah.edu`** (#437), the URL the platform team gives for the test Federation and the one `helm.sh --env test` (sci-ndp/ndp-ep-helm) already uses. It was `https://federation.ndp.utah.edu/test`, which reaches the same service, so Endpoints that remembered it keep working. The URL is printed at the start of every run and written to `install.log`.

## [1.0.1] - 2026-11-18

### Fixed
- **S3 Management shows the write controls only to the Endpoint's admins** (#399). Since 1.0.0, creating and deleting buckets, uploading and deleting objects need the `admin-area` gate. The page still showed those controls to editors, who only learned from the 403 that they could not use them.
  - The page reads `effective_role` from `/user/info`. Admins see the controls as before.
  - Everyone else gets a read-only view, with a notice: they can list, download, see metadata and generate download links.
  - If the role cannot be read, the view is read-only too.
  - New tests in `ui/src/pages/S3Management.test.js`.
  - Verified against a real Keycloak 26.5.1 and MinIO, with a client with gates and one without (Federation 1.x): on both, `/user/info` reports `admin` and `writer`, the admin creates a bucket (201), and the editor lists (200) but cannot create (403).

## [1.0.0] - 2026-11-18

Permissions move to Keycloak. How to upgrade, and what changes for each kind of Endpoint client, is in [docs/upgrading-to-1.0.md](docs/upgrading-to-1.0.md).

### Changed
- **Keycloak decides every permission.** Each guarded route asks Keycloak, with the caller's own token, whether they pass a gate of the Endpoint's client (`OIDC_SERVICE_CLIENT_ID`, `ep-<config-id>`): `admin-area`, `editor-area` or `viewer-area`, which follow the user's level (`admins`, `editors`, `viewers`) in the Endpoint's group `ndp_ep/ep-<config-id>`. It is the same decision call the Federation makes. The `roles` and `groups` the AAI API reports no longer count. The route dependencies are the gates themselves, `ep_admin_gate`, `ep_editor_gate` and `ep_viewer_gate` in `api/services/auth_services/ep_access_gate.py`; `authorization_service.py` and its role-name matchers are removed. `/user/info` reports `effective_role` from the gates and, when `OIDC_SERVICE_CLIENT_ID` is set, lets in only users with a level.
- **One identity-provider setting, `KEYCLOAK_URL`.** The AAI API (`<KEYCLOAK_URL>/api`) and the realm (`<KEYCLOAK_URL>/realms/<AUTHZ_REALM>`) are derived from it. `AUTH_API_URL` is still read when it is not set, keeping only its host. This also fixes username/password login and access-request approval, which were sent to paths that answer 404.
- **Approving an access request** adds the user to `ndp_ep/<OIDC_SERVICE_CLIENT_ID>` at the tier's level (`viewer`, `editor` for writer, `admin`) with one `/group/add-user` call, sending a `/client/login` token for `OIDC_SERVICE_CLIENT_ID`/`OIDC_SERVICE_CLIENT_SECRET` as `X-Client-Assertion`.
- **The installer** asks for the identity provider's host and writes `KEYCLOAK_URL`, and writes `OIDC_SERVICE_CLIENT_ID` and `AUTHZ_REALM` from the Federation registration when it names this Endpoint's own client.
  - The host is chosen as since 0.34.83 (#365): `--auth-api-url`, then the remembered or typed value, then the Federation's `auth_api_url`, then the test identity provider for `--env test` (or the test Federation's URL), production otherwise. Only its host is written, and `KEYCLOAK_URL` is always written.
- **`GET /status/`** reports `keycloak_url` instead of `auth_api_url`, and no longer `group_based_access`.

- **Writing to S3 needs the Endpoint's `admin-area` gate.** Creating and deleting buckets, uploading, presigned upload URLs and deleting objects were open to editors; the routes that read (listing, metadata, download, presigned download) keep `editor-area`. Tests in `tests/test_minio_routes_auth.py`.

### Removed
- `AUTHZ_CLIENT_ID`: replaced by `OIDC_SERVICE_CLIENT_ID`.
- `GROUP_NAMES` and `ENABLE_GROUP_BASED_ACCESS`: the group follows from `OIDC_SERVICE_CLIENT_ID`, and the entry check applies whenever it is set. `GROUP_NAMES` is still read when `OIDC_SERVICE_CLIENT_ID` is empty: an entry `ndp_ep/ep-<config-id>` gives `OIDC_SERVICE_CLIENT_ID=ep-<config-id>`, with a warning in the log, so an Endpoint installed before this release keeps its permissions after upgrading instead of answering 403 to everyone. New tests in `tests/test_client_from_group_names.py`.

### Compatibility
- **Endpoint clients without gates keep working** (#433). Clients created by Federation 1.x, which production and test still run, have no `admin-area`/`editor-area`/`viewer-area` gates, and Keycloak answers them `400` "Client does not support permissions". On such a client the Endpoint decides from the user's roles and groups as before (`ndp_admin`, `group:ndp_ep/<client>:admin|editor|writer|viewer`, `GROUP_NAMES`, membership of the group for viewers) and logs it once; once the client is adopted the gates decide. So this release can be deployed before Federation 2.x. Verified against Keycloak 26.5.1 with a client with gates and one without. New tests in `tests/test_gates_without_client_gates.py`.
- **Approval without `OIDC_SERVICE_CLIENT_SECRET`** goes without `X-Client-Assertion`, with a warning, instead of answering 503. The AAI in production does not check the calling app yet.
- Both are listed, with when to remove them, in `docs/compatibility-shims.md`.

**Breaking:** without `OIDC_SERVICE_CLIENT_ID` every guarded route answers 403. On a client with gates, users who could write only through a realm role (`ndp_writer`, `group:<g>:writer`) are refused until they hold the editor or admin level.

## [0.34.86] - 2026-11-16

### Fixed
- **Affinities follows the catalog** (#279, #280). Datasets and services were registered in Affinities once, at creation, and only by `POST /dataset` and `POST /services`. Renaming a dataset left its old title in Affinities; deleting it left the record, its relationship with the Endpoint and its triple behind; and datasets registered through `POST /url`, `/s3` or `/kafka` never reached Affinities at all.
  - **Every create** (`POST /dataset`, `/url`, `/s3`, `/kafka`, `/services`) registers in Affinities, with the relationship and the triple, and stores the UUID as `ndp_affinity_uuid`. The registration code is in one place, `api/services/affinities_services/sync.py`, instead of copied in two routes.
  - **Every update** (`PUT`/`PATCH` of `/dataset`, `/url`, `/s3`, `/kafka`, `/services`) replaces the record's title and metadata with the current ones. A dataset with no `ndp_affinity_uuid`, such as one created before this release, is registered on its next update, and one whose record Affinities no longer has is registered again.
  - **Every delete** (`DELETE /resource`, `DELETE /resource/{name}`, and the datasets deleted with an organization) removes the record; Affinities removes its relationship and triple with it. For a service, the triple it was registered with is deleted too, since triples name services in a list Affinities does not cascade. A dataset deleted in CKAN is only marked deleted there, but it counts as deleted.
  - As before, none of this fails the request: a problem reaching Affinities is logged. `POST /dataset/{id}/publish`, resource-only changes and changes made directly in the catalog do not reach Affinities; see `docs/affinities-integration.md`.
  - `AffinitiesClient` gains `update_dataset`, `update_service`, `delete_dataset` and `delete_service`; `delete_organization` now returns the datasets it deleted.
  - New tests in `tests/test_affinities_sync.py`, against a stand-in Affinities that keeps its records in memory. Verified with this branch against a real Affinities (PostgreSQL) and a MongoDB catalog: a URL dataset created through `POST /url` was registered, linked to the Endpoint and given its triple; `PATCH /url/{id}` changed its title and notes in Affinities without a second record; after its record was deleted in Affinities by hand, the next update registered it again; `DELETE /resource` left no record or triple. A service went through the same create, rename and delete, and no triple of it was left.

### Tests
- **Two disabled test files run again** (#260): `tests/test_search_routes_get.py` (8 tests, `GET /search`) and `tests/test_metrics_organization.py` (6 tests). Both passed unchanged; they were only named `*.py.disabled`.
  - `test_pelican_routes.py.disabled` and `test_update_kafka_datasource.py.disabled` stay disabled. They no longer pass: the Pelican routes now require authentication, and the Kafka tests patch a `ckan_settings` the service no longer has. Both areas are rewritten by #389, so they are left until it is merged.

## [0.34.85] - 2026-11-12

### Fixed
- **`POST /search` keeps the organization when a search term is given** (#427). With `search_term` set, the query was the term alone and `owner_org` was ignored, so the Search page's organization filter listed other organizations' datasets once a term was typed (`{"owner_org": "opentopography", "search_term": "lidar"}` returned 985 datasets from the global catalog, 844 of them from `usgs-3dep`).
  - The organization is now sent to the catalog as a filter query (`organization:"<name>"`) next to the term, so the paging and `X-Total-Count` count that organization only.
  - `dataset_name`, `dataset_title` and `dataset_description` are still ignored with `search_term`, as documented.
  - New tests in `tests/test_post_search_org_and_term.py`.

## [0.34.84] - 2026-11-11

### Changed
- **`POST /search` asks the catalog for 100 datasets at a time and returns at most 1000 per response** (#424). It asked for 1000 full datasets per request, the size that hit the global catalog's 15 s timeout in #402, and kept asking until nothing came back, so a broad search read and returned every match at once.
  - It takes the same `offset` and `limit` (1–1000, default 1000) query parameters as `GET /search` (#420), and reports the catalog's number of matches in `X-Total-Count`.
  - Both count the catalog's matches before the resource fields and `search_term` are checked, so a page can hold fewer than `limit` datasets.
  - A client that needs more than 1000 matches now pages through them, the Python library's `advanced_search` included.
  - The body and its fields are unchanged. New service function `search_datasource_page` returns the page and the total.
- **The Search page pages the organization filter too.** It shows the first 100 datasets of the organization, "Showing N of M", and Load more (`requestDatasetPage` in `services/searchPaging.js`). The services list keeps one request.
  - New tests in `tests/test_post_search_paging.py` and `ui/src/services/searchPaging.test.js`.

## [0.34.83] - 2026-11-11

### Fixed
- **Endpoints installed for the test platform, or another one, check tokens with that platform's identity provider** (#365, with the cause Saleem Alharir added). `AUTH_API_URL` always stayed on production, so such an Endpoint refused every token from its own platform.
  - `--env test` (what the test platform's create-endpoint page sends) now gives `https://idp-test.nationaldataplatform.org/temp/information`, also when `--federation-url` is given.
  - The prompt offers the remembered AAI, or that of `--env`, instead of always production.
  - The `auth_api_url` the Federation returns with the configuration (sci-ndp/ndp-federation#134) is used when nothing else names one; Enter on the offered fallback lets it apply.
  - `AUTH_API_URL` is always written, so a re-run cannot fall back to `example.env`'s production default.

### Added
- **`--auth-api-url <url>`**, so unattended runs can set it. It wins over the remembered and Federation values.
  - New tests in `install/tests/test_aai_url_default.py`.

## [0.34.82] - 2026-11-10

### Added
- **Search results a page at a time, with the number of matches** (#420). `GET /search` looked at no more than the first 1000 matching datasets and said nothing about the rest. On the global catalog `GNSS` matches 1124, so 124 could not be reached.
  - `GET /search` takes `offset` (default 0) and `limit` (1–1000, default 1000), still asking the catalog for at most 100 datasets per request (#402).
  - It reports the catalog's number of matches in a new `X-Total-Count` header, exposed to browsers through CORS.
  - The body is still a list, so existing clients (the Python library included) are unaffected.
  - New service function `search_datasets_page` returns the page and the total.
- **The Search page shows the first 100 datasets, "Showing N of M matching datasets", and a Load more button** while the catalog has more (new `DatasetPager` component and `services/searchPaging.js`). With "Only mine" it says how many matches were looked through.
  - Searches filtered by organization (`POST /search`) are not paged yet: #424.
  - New tests in `tests/test_search_paging.py`, `ui/src/services/searchPaging.test.js` and `ui/src/components/DatasetPager.test.js`.
  - Verified with the image of this release against the global catalog: `GET /search?terms=GNSS` answers `X-Total-Count: 1124`, and `offset=1100&limit=100` returns the last 24. On the Search page, Load more went 98 → 198 → … → 1122 of 1124 and then disappeared; the other 2 belong to the `services` organization, which the Datasets list leaves out.

## [0.34.81] - 2026-11-10

Installer options for unattended and self-hosted installs, all reported by Saleem Alharir.

### Added
- **`--ckan-global-url <url>`** (#413). The installer never wrote `CKAN_GLOBAL_URL`, so every Endpoint searched the production global catalog, including those of test, staging or self-hosted platforms.
  - The URL is written to `.env`, kept in the install state for re-runs, and is one of the remembered settings.
  - Without the option, the Endpoint's default (production) applies as before.
  - `example.env` now documents the setting.
- **`--bind <address>`** publishes every port on one IP address, e.g. `127.0.0.1` behind a reverse proxy or tunnel (#418).
  - It covers the Endpoint's port, the bundled services' ports and the bundled CKAN's nginx.
  - The installer writes a `docker-compose.override.yml` next to each Compose file (new `install/bind_ports.py`). The ports are read from the Compose files themselves, and `!override` replaces each service's port list.
  - It needs Compose 2.24 or later.
  - The address is kept on re-runs; `--bind all` removes the files.
  - An override the installer did not write is never touched.
  - Without `--bind` nothing changes: ports stay on every interface, IPv6 included.
- **`--no-remembered-settings`** skips reading the remembered settings.

### Changed
- **Affinities is on by default when the configuration holds the Affinities URL and this Endpoint's Affinities id** (#414), as NetBird is since #363.
  - `--no-affinities` turns it off and is remembered.
  - `--affinities` still stops when either value is missing.
  - Without the id it stays off.
- **Unattended runs read the remembered settings when given the owner's token** (#417). Only a terminal read them, so `--ndp-token-file … --yes` fell back to defaults, including the production AAI URL.
  - With `--config-id` and `--ndp-token-file`, they are now loaded and the run says so.
  - They are only read, never written, and command-line options still win.

### Fixed
- **No demo credentials for services that are not installed** (#419). With no MongoDB or MinIO installed and none given, `.env` carried `example.env`'s published values (`admin123`, `minioadmin123`). They are now empty. Installing one still generates its own.
  - Tests: new `install/tests/test_unattended_and_deployment_options.py` (20 tests, the real installer against a stand-in Federation); 14 fail on 0.34.80. `test_netbird_affinities.py` now expects Affinities on when the configuration has its id.
  - Real check of `--bind 127.0.0.1` with Docker Compose 2.40:
    - `docker compose config` on the generated overrides shows `host_ip: 127.0.0.1` on all 15 ports of `docker-compose.yml` (every profile) and on the CKAN project's nginx;
    - a container started with an override listens only on `127.0.0.1`, and without one on `0.0.0.0` and `[::]`.

## [0.34.80] - 2026-11-10

### Fixed
- **Re-running the installer does what the command line says** (#415, reported by Saleem Alharir). Together, these made a real install of a test Endpoint take three runs.
  - **Command-line options win over remembered settings.** The remembered settings replaced options already parsed, so with a remembered `backend=none`, `--backend ckan` installed no catalog. Now:
    - `--backend`, `--ep-api-port`, `--mongodb-url`, `--ckan-url`, `--access-requests`, `--s3`, `--s3-endpoint` and `--s3-secure` are kept over what the Federation remembers, and the questions offer them by default;
    - a remembered catalog URL is only reused with the backend it belongs to.
  - **The port question no longer moves the Endpoint.** It re-negotiated `--ep-api-port`, and on a re-run it offered the next port because the Endpoint's own container held it. A port given with `--ep-api-port`, or held by this checkout's own container, is now offered as it is. The own-container check is shared with the one before `compose up` (#332).
  - **`--dry-run` no longer writes the remembered settings to the Federation.** It says what it would save.
- **The `.env` overwrite question comes before any work, and Enter means yes** (#416). On a re-run, `.env already exists. Overwrite? [y/N]` came after CKAN was built and NetBird joined, and Enter aborted the upgrade with nothing changed.
  - It is now asked right after the questions, before the registration is fetched or anything is built, with **Yes** as the default; the previous file is always kept as `.env.backup.<date>`.
  - Answering no stops the run with nothing changed.
  - New `--overwrite-env` skips only this question; `--yes` still skips them all.
  - New tests in `install/tests/test_reinstall_flags.py` (pseudo-terminal runs against a stand-in Federation); 10 of the 11 fail on 0.34.79.

## [0.34.79] - 2026-11-10

### Added
- **The installer keeps the Endpoint's service client from its registration** (#412, from Saleem Alharir's #411). Registering an Endpoint creates a confidential Keycloak client for it, `ep-<config-id>`, and the Federation hands its id and secret to the owner. The installer printed the id and dropped both, so the Endpoint could not get a client-credentials token, which approving access requests needs with the AAI API's new `/group/add-user` (sci-ndp/ndp-keycloak-aai#12). They are now written to the new `OIDC_SERVICE_CLIENT_ID` and `OIDC_SERVICE_CLIENT_SECRET`, read by the API as `oidc_service_client_id` and `oidc_service_client_secret` (a `SecretStr`).
  - The secret is never printed: the installer says it was saved, and `--dry-run` shows `OIDC_SERVICE_CLIENT_SECRET=(set, not shown)`.
  - This is not the browser sign-in client: `OIDC_CLIENT_ID` and `OIDC_ENABLED` are left as they were.
  - A registration that names `default-ep-client` (its Keycloak client was never created, sci-ndp/ndp-federation#138) is not kept; the installer warns instead.
  - The old NDP-EP `setup.sh` used this secret only for its JupyterHub install. That install, and its Kafka install, did not come over when NDP-EP switched to this installer on 2026-10-02; `install/README.md` now says so.
  - New tests in `install/tests/test_service_client.py` (real installer, `--dry-run`, against a Federation served by the test) and `tests/test_service_client_settings.py`.

## [0.34.78] - 2026-11-09

### Fixed
- **The installer's questions no longer appear above their explanation** (#404). Since the install log (#374), stdout and stderr reach the terminal through two separate `tee` processes. Explanations are echoed on stdout and questions were printed by `read -p` on stderr, so on a busy machine a question could overtake the text before it ("Configuration id (blank to skip):   Identifies this Endpoint's registration…"). While the log is active and stdout goes to a terminal, questions are now printed on stdout, the same path as their explanation; otherwise they are asked as before. The same applies to the uninstall and `.env` overwrite confirmations.
  - This is also why `install/tests/test_backend_flag_interactive.py` failed intermittently in CI: it answers a question when it is the last line, and the installer waited at a question that was not. Running those tests 20 in parallel failed 9 of 25 before and passes 35 of 35 now, twice.
  - The pseudo-terminal tests now report where the installer stopped instead of only a timeout. New test with a deliberately slow `tee` that fails on 0.34.77.

## [0.34.77] - 2026-11-09

### Added
- **A summary of STAC collection resources in the dataset view** (#405). A resource that is a STAC collection showed only a link to its `collection.json`: for the GLSR Endpoint, 146 KB of JSON listing 1313 item paths, which browser STAC viewers cannot read either because the file server sends no CORS headers. Such resources now have a **Collection summary** button that shows the collection's title, description, license, period, item count and summaries (e.g. 27 models, 6 scenarios), its extent on the map, and its items, filtered by name and opened one at a time to get their download links. Every other resource looks as before.
  - The Endpoint reads the collection: new routes `GET /stac/collection` and `GET /stac/item`, public like `GET /search`. They only read the URL of a resource of a public dataset in the local or global catalog, and items that collection links to; http(s) only, no loopback, link-local, multicast or reserved addresses, at most three redirects, `STAC_MAX_BYTES` (5 MB) and `STAC_FETCH_TIMEOUT_SECONDS` (10 s), cached for `STAC_CACHE_SECONDS` (10 min). `STAC_SUMMARY_ENABLED=False` turns it off. See `docs/configuration.md`.
  - New tests in `tests/test_stac_summary.py` and `ui/src/components/StacCollectionSummary.test.js`.
  - Verified with the image of this release and a local MongoDB catalog holding a dataset whose resource is the GLSR collection (`utah-cmip6.ndp.utah.edu/files/stac/collection.json`): the summary showed 1313 items, 1979–2099, 27 models and 6 scenarios with the Great Salt Lake Basin on the map; filtering by `MIROC6 ssp370` left 13 items; opening one showed its period and the link to its NetCDF file. The file-server resource of the same dataset shows no button and answers 422; an item URL that is not in the collection answers 404 without being read.

## [0.34.76] - 2026-11-09

### Fixed
- **Endpoints with a MongoDB catalog find datasets by name again** (#406). 0.34.75 sent every search term as a phrase (#402). That suits CKAN, whose text field includes the dataset's name, but the MongoDB catalog searches only title, tags and notes, where a phrase like `"glsr-stac-test"` matched nothing, so a dataset could no longer be found by a name that is not in its title. Phrases are now used only with CKAN catalogs; MongoDB catalogs search as they did before 0.34.75.
  - New tests in `tests/test_search_pages_and_phrases.py`.
  - Verified on a local Endpoint with a MongoDB catalog: `glsr-stac-test` returned nothing with 0.34.75 and returns the dataset now; the global catalog still answers `macav2` with an empty result in 0.7 s and `water-bodies` with its dataset.

## [0.34.75] - 2026-11-09

### Fixed
- **Searching the global catalog no longer fails with "Global catalog is not reachable" while it is up** (#402). The search asked CKAN for 1000 full datasets in one request, with each term unquoted. CKAN splits a term like `macav2` into `macav` and `2`, so on the global catalog it matched 4224 datasets, the request ran into the catalog's 15-second gateway timeout, and the 504 was reported as the catalog being unreachable. The Search page uses the global catalog by default, so this reached users of every Endpoint.
  - Each term is now searched as a phrase (`"macav2"`, `title:"macav2"`), so CKAN returns only datasets with those parts together.
  - Results are asked for 100 at a time, looking at no more than the 1000 datasets the single request used to return.
  - An error from the catalog, a timeout included, now says the catalog could not answer the search, not that it is unreachable.
  - A leftover `print` no longer writes every dataset found to the logs.
  - New tests in `tests/test_search_pages_and_phrases.py`.
  - Verified against the global catalog, before and after: `macav2` went from a 503 after 15.6 s to an empty result in 0.7 s; `water` (370 datasets), `climate` + `utah` (51) and `water-bodies` (1) return the same datasets as before.

## [0.34.74] - 2026-11-09

### Added
- **Each release opens the pull request that installs it from NDP-EP** (#400, sci-ndp/NDP-EP#16). New Endpoints install the release pinned in `setup.sh` of sci-ndp/NDP-EP, and that pin was raised by hand after every release, so new Endpoints kept installing an older one whenever nobody remembered. After publishing a release that is not a prerelease, `docker-publish.yml` now opens a one-line pull request there raising `EP_VERSION`; merging it makes new installations use the release, closing it holds the release back. A release not newer than the pinned one opens nothing, and re-running the workflow does not open a second pull request.
  - The job needs the `NDP_EP_PR_TOKEN` secret (Contents and Pull requests, read and write, on sci-ndp/NDP-EP). Without it the job fails and says to raise the pin by hand.
  - The pin is rewritten by `scripts/bump_ndp_ep.py`. New tests in `tests/test_bump_ndp_ep.py`.
  - The job's script was run against a clone of sci-ndp/NDP-EP with the push and the pull request stubbed: v0.34.74 raised the pin and committed it, v0.34.73 and v0.35.0-rc1 changed nothing, and without the token it stopped with the message above.

## [0.34.73] - 2026-11-06

### Fixed
- **The installer reads a configuration from Federation 2.0.0.** That release gives `GET /ep/{config_id}` only to an admin of the Endpoint, decided from the caller's Bearer token (sci-ndp/ndp-federation#130), and `install.sh --config-id` sent none, so every installation stopped with `Federation returned HTTP 401` (#397). The installer now sends the user's NDP access token when it has one, and otherwise asks for it only when the Federation turns the request down, so Federations that answer without a token are read as before. The token is got once and reused for the remembered settings and the NetBird setup key instead of being asked for again; it is still never written anywhere. A rejected token and an account that is not the Endpoint's admin now say so instead of printing the HTTP code. A Federation that cannot be reached is reported as such again; the code read `HTTP 000000` because `000` was appended to curl's own `000`.
  - New tests in `install/tests/test_config_token.py` and `install/tests/test_device_login.py`.
  - Verified against a local Federation built from sci-ndp/ndp-federation#130 (using the production identity provider) and against Federation 1.14.0:
    - 1.14.0 without a token: the registration was read and written to `.env`, as before;
    - 2.0.0 without a token: the installer stopped and named `--ndp-token-file`;
    - 2.0.0 with a token the identity provider rejects: it said the token was not accepted;
    - an unreachable Federation: "Could not reach the Federation".
  - The device-flow sign-in was checked against idp-test with its test client up to the link and code; idp has no client for it yet.

### Added
- **Signing in from the installer with the OAuth device flow** (#397). With `--login-client-id <id>` (or `NDP_LOGIN_CLIENT_ID`) the installer shows a link and a code, waits while the user signs in there, and uses the token it gets instead of asking for one to be pasted. The client must be a public client with the device flow enabled; `--login-issuer` (or `NDP_LOGIN_ISSUER`) names its realm, `https://idp.nationaldataplatform.org/realms/NDP` by default. It is off by default because the production identity provider has no such client yet. The sign-in is `install/device_login.py`.

## [0.34.72] - 2026-11-06

### Added
- **Admins are told when a newer ep-api release exists.** An Endpoint had no way to say it was out of date, so admins only learned about new releases, security fixes included, by checking GitHub themselves.
  - The new route `GET /status/version` (same authentication as `/status/`) returns the installed version, the latest published release, `update_available`, and links to that release's notes and its CHANGELOG.
  - The latest release is read from the GitHub releases API and kept for 6 hours (`RELEASE_CHECK_INTERVAL_SECONDS`). A failed lookup is retried after 15 minutes, and until then the route answers with the latest version unknown.
  - `RELEASE_CHECK_ENABLED=False` turns the check off for Endpoints without internet access. `RELEASE_CHECK_URL` points it elsewhere.
  - The Dashboard shows admins a notice with both links when an update is available. Nobody else sees it, and nobody else asks for it.
  - New tests in `tests/test_release_check.py` and `ui/src/components/UpdateNotice.test.js`.
  - Verified with the image against GitHub:
    - with the version set to 0.34.70, the route reported 0.34.71 as available, with working links, and the Dashboard showed the notice to an admin;
    - with `RELEASE_CHECK_ENABLED=False`, GitHub was not asked and no update was reported;
    - without a token, the route answered 401 (#395).

## [0.34.71] - 2026-11-03

### Fixed
- **NetBird joins when the person installing has a directory account.** NetBird's CLI resolves the sudo invoking user (`SUDO_USER`) from local accounts only and refuses to go on when it cannot, so on a host whose users come from LDAP/SSSD (not in `/etc/passwd`), as on CHPC machines, `sudo netbird up` failed with "resolve sudo invoking user …: refusing to fall back to root": the installer stopped with `--netbird`, or carried on without NetBird by default. For such an account the installer now runs `netbird up` without the sudo user variables (`env -u SUDO_USER -u SUDO_UID -u SUDO_GID`), the command that joined by hand on ndp-prod-248; local accounts are unchanged. New tests in `install/tests/test_netbird_directory_account.py`, with a `netbird` stub that fails the way the real client does. Not run against a real directory account here: that needs a host like ndp-prod-248 (#369).

## [0.34.70] - 2026-11-03

### Fixed
- **In a terminal, the catalog question keeps what `--backend` chose.** "Which local catalog should this Endpoint use?" always offered 1 (None), so `install.sh --backend mongodb` (or `ckan`) run interactively switched to no catalog when the operator pressed Enter. The default now follows `--backend`, and `--mongodb-url` / `--ckan-url` for an existing one, as well as the remembered settings; for an existing MongoDB or CKAN the URL and CKAN username given on the command line are offered as defaults, and a key given with `--ckan-api-key` is no longer asked for again (and so no longer replaced by an empty answer). New tests in `install/tests/test_backend_flag_interactive.py`, which drive the installer on a pseudo-terminal. Verified with a real interactive install on this machine (`--instance t366 --backend mongodb`, Enter at every question): the question offered `[2]` and the Endpoint came up with `LOCAL_CATALOG_BACKEND=mongodb` and its MongoDB container; v0.34.69 offered `[1]` for the same command (#366).

## [0.34.69] - 2026-11-03

### Fixed
- **A restarted Endpoint keeps its port.** The installer passed the Endpoint's host port (`EP_API_PORT`) only on the `docker compose` command line, so restarting or recreating the Endpoint by hand with `docker compose up` in its checkout published it on the default 8002: with two Endpoints on a host the second one failed with "port is already allocated", and a single Endpoint on another port would move silently. The installer now also writes `EP_API_PORT` to `.env` (documented in `example.env`), as it already did for the other host ports of a named instance. An Endpoint installed earlier gets it the next time the installer runs. New tests in `install/tests/test_ep_api_port_in_env.py`. Verified with a real install on this machine (`--instance t370 --ep-api-port 8170`, next to an Endpoint on 8002): `docker compose up -d --force-recreate api` without the port kept it on 8170; with `EP_API_PORT` removed from `.env`, as earlier versions left it, the same command failed with "Bind for :::8002 failed: port is already allocated" (#370).

## [0.34.68] - 2026-11-03

### Security
- **The bundled JupyterLab no longer uses a public token.** `docker-compose.yml` started the JupyterLab of the `jupyter` and `full` profiles with `JUPYTER_TOKEN: testing_token` and `--NotebookApp.token='testing_token'`, a value published in this repository, so anyone who could reach its port (8888, published on every interface) could run code in the container. The token now comes from `JUPYTER_TOKEN` in `.env` (new in `example.env`, empty); left empty, JupyterLab generates a random token at start and prints it in its log. The installer does not start JupyterLab, so it does not set one. A JupyterLab started earlier keeps `testing_token` until its container is recreated. New tests in `tests/test_compose_jupyter_token.py`. Verified with the real image: with `JUPYTER_TOKEN` empty, `testing_token` was refused (403) and the token from the log accepted; with `JUPYTER_TOKEN` set, only that value was accepted; the previous compose file accepted `testing_token` (#388).

## [0.34.67] - 2026-11-03

### Fixed
- **Error responses keep their headers.** The `HTTPException` handler rebuilt every error as a new JSON response from the status and detail only, so headers set on the exception were dropped. The visible one was `WWW-Authenticate: Bearer`, which `get_current_user` sets on every 401 and which never reached the client, so a 401 did not say which scheme to use (RFC 6750). The handler now passes the exception's headers through. New tests in `tests/test_exception_headers.py`. Verified against the production identity API: a rejected token got `401` without the header on 0.34.66 and `401` with `WWW-Authenticate: Bearer` with this version (#387).

## [0.34.66] - 2026-11-02

### Fixed
- **A token the authentication service cannot decode is a 401, not a 502.** The authentication service answers 400 for a malformed or unknown token (`{"error": "Failed to decode token", ...}`), and anything other than 401, 403 or 500 was reported as `502 Bad Gateway`, so a client saw a server failure for a rejected token and could not tell that it had to log in again or refresh. A 400 now answers `401 Unauthorized` with `WWW-Authenticate: Bearer` and the service's reason; 502 stays for an unreachable service, 5xx and unexpected answers. New test in `tests/test_get_current_user_errors.py` (#384).

## [0.34.65] - 2026-11-02

### Security
- **The development test token is off unless set.** `TEST_TOKEN` defaulted to `testing_token`, a value published in this repository, and `example.env`, which the installer renders `.env` from, set the same value, so every installer-made Endpoint accepted `Bearer testing_token` as a platform administrator without contacting the identity service. The code default and `example.env` are now empty, an empty `TEST_TOKEN` matches no token (not even an empty one), and the installer writes `TEST_TOKEN` empty itself, so a later change to `example.env` cannot turn it back on. A configured value still works for local development. An Endpoint installed earlier keeps `testing_token` in its `.env` until the installer runs again or the line is emptied and the `api` container recreated (`docs/operations.md`). New tests in `tests/test_test_token_default.py` and `install/tests/test_test_token_blank.py` (#383).

## [0.34.64] - 2026-10-23

### Added
- **Each release carries its installer and a checksum.** The documented install was `bash <(curl …/main/install/install.sh)`: an unversioned URL with nothing to check the bytes against, so neither an operator nor a security policy could verify what was about to run as their user, and no one could say afterwards which program an Endpoint had run. The release workflow now attaches `install.sh` and `SHA256SUMS` to every release (built by `scripts/build_installer_asset.py`), and `install/README.md` documents downloading both for a version, `sha256sum -c SHA256SUMS`, then running it. The asset is `install/install.sh` of that tag with one line set, `INSTALLER_RELEASE`, so it installs its own release rather than the newest (`--ref` and `EP_REPO_REF` still choose another). The checksum of the installer that ran is recorded as `INSTALLER_SHA256` in `.env.install-state`, next to `INSTALLER_VERSION`. Not signed yet: a signature needs a key held by the organization, still to be decided. New tests in `tests/test_build_installer_asset.py` and `install/tests/test_default_release_ref.py`. Verified with a real install: the asset built for v0.34.63 passed `sha256sum -c`, cloned v0.34.63 although run from outside any checkout, and the Endpoint it installed answered healthy (#373).

## [0.34.63] - 2026-10-23

### Added
- **`status`, `stop`, `start` and `uninstall` for an installed Endpoint.** The installer could only install: stopping an Endpoint meant guessing its Compose project and port, removing one was a hunt through containers, volumes, the CKAN it set up and the `.env.backup.*` files that hold old credentials, and support could not ask what was running without reading `.env`. The same script now takes a command, from the checkout or from the web (where it acts on the installed checkout without fetching or moving it), and finds everything by the Compose project's labels. `status` reports instance, project, installer version, catalog, containers, port, `/health`, NetBird and the CKAN set up for it, and changes nothing. `stop` and `start` stop and start the Endpoint's containers and its CKAN as they were created, so the port stays (a bare `docker compose up` publishes the default port, #370). `uninstall` asks first (`--yes` without a terminal), removes the containers, networks, the CKAN containers the installer created and the `.env.backup.*` files, keeps the data, `.env` and install state so a later install brings it back with its data, and with `--remove-data` deletes the volumes, `.env` and the install state too; it never deletes the checkout and leaves NetBird, saying how to leave it. The install state now records `EP_API_PORT`, `CKAN_DIR` and `CKAN_CREATED`. New tests in `install/tests/test_lifecycle_commands.py`. Verified on this machine: an Endpoint with MongoDB and MinIO installed, reported by `status`, stopped (port no longer answering) and started (healthy on the same port, its bucket still there), uninstalled keeping its volumes and reinstalled with its data, then uninstalled with `--remove-data` leaving no container, volume or credential file; `status` from the web reported two Endpoints installed with 0.34.56 on the same host, each with its own port and health (#372).

## [0.34.62] - 2026-10-23

### Security
- **The bundled MongoDB and MinIO get credentials of their own.** They were created with the same demo pairs on every Endpoint (`admin`/`admin123`, `minioadmin`/`minioadmin123`), and a named instance publishes both on host ports, so a database and an object store on the LAN were behind passwords anyone can look up. A new installation now generates a MongoDB root password and MinIO keys (Python `secrets`), keeps them in `.env.install-state` and reuses them on re-runs; `docker-compose.yml` starts the services with them (`MONGODB_ROOT_PASSWORD`, new in `example.env`, and `S3_ACCESS_KEY`/`S3_SECRET_KEY`), falling back to the demo values only when they are not set. An Endpoint whose service already holds data keeps what it was created with -- found in the install state, in its current `.env`, or, with neither, by its data volume -- since MongoDB and MinIO only open their data with those, and the installer warns on every run that it still uses the demo password; `docs/operations.md` explains how to change it. An external MongoDB or S3 is untouched.
- **The NetBird client is installed from a pinned, checksummed release.** The installer piped NetBird's install script, unpinned and unverified, into a root shell. Where `netbird` is missing it now downloads the release pinned in `install/netbird.sha256` (0.81.3, linux amd64/arm64, checksums taken from that release and checked against the downloaded files), installs it only if its SHA-256 matches, and installs and starts its service; a mismatch is reported and nothing is installed. Machines that already have the client are not touched.
- **Turning CKAN certificate checks off is said.** The installer set `CKAN_VERIFY_SSL=False` for the CKAN it installs (self-signed certificate) without a word; it now warns on every run and `docs/configuration.md` explains the trade-off.

New tests in `install/tests/test_bundled_credentials.py` and `install/tests/test_netbird_affinities.py`. Verified on this machine with real installs: a new Endpoint with MongoDB, MinIO and access requests started with generated credentials, created an organization in MongoDB and a bucket in MinIO, refused `admin123`, and kept its credentials and data across a re-run; an Endpoint installed with 0.34.61 and upgraded kept `admin123` with the warning and its data, and changing its password as `docs/operations.md` says left it healthy with `admin123` refused; the pinned NetBird 0.81.3 was downloaded from GitHub and verified, and a tampered checksum was refused (#375).

## [0.34.61] - 2026-10-23

### Changed
- **Installed from the web, the installer runs the latest release instead of `main`.** `bash <(curl …/install.sh)` cloned `main`, so the same command installed a different program from one week to the next, a bad push reached every new installation and every upgrade at once, and nobody could tell afterwards which installer an Endpoint had run. It now resolves the newest release tag (`vX.Y.Z`, compared as versions; pre-releases skipped), prints `Installer version: vX.Y.Z (latest release)` and clones that; a re-run moves an existing checkout to the newest release. `--ref <tag|branch>` installs another version (`main` for the development one), and `EP_REPO_REF` keeps working, the flag winning; the platform's `setup.sh`, which pins its version with `EP_REPO_REF`, is unaffected. A repository with no release falls back to `main` and says so; one whose releases cannot be listed stops with a message naming `--ref`. The version that ran (`git describe`) is recorded as `INSTALLER_VERSION` in `.env.install-state`. New tests in `install/tests/test_default_release_ref.py`, against a local repository with releases, a pre-release and newer commits on `main`. Verified with a real piped install from GitHub: it resolved and cloned v0.34.60, built it and the Endpoint answered healthy (#371).

## [0.34.60] - 2026-10-23

### Added
- **Building and starting has a time limit.** The installer ran `docker compose up -d --build`, for the Endpoint and for the CKAN it sets up, with no limit, so a pull stalled on a registry, a Docker Hub rate limit or a proxy kept the run waiting for ever after every earlier step had reported success, and an unattended install just looked busy. Both now run under `--compose-timeout` (minutes, or seconds with an `s` suffix; 30 minutes by default, `0` for no limit), print a line every minute while they work, and when the limit runs out the run stops saying what to check (reaching the registry with `docker pull`, the rate limit, a proxy) and that running it again carries on. A compose that fails outright is reported as such, with its exit code, instead of ending the run without a message. Without `timeout` (coreutils) there is no limit and the installer says so. New tests in `install/tests/test_compose_timeout.py`. Verified with a real install on this machine: with `--compose-timeout 2s` the image build was stopped after 3 seconds with that message, and running the installer again without the flag finished the install, healthy (#376).

## [0.34.59] - 2026-10-23

### Added
- **Every installer run leaves a log.** The installer only wrote to the terminal, so a run that failed unattended, or ten minutes in, left nothing on the machine to say what it was asked to do or where it stopped. Each run is now appended to `install.log` in the checkout (`~/ndp-ep` or `~/ndp-ep-<instance>` from the web), mode 600, starting with a header (time, `git describe` of the installer, arguments with `--ckan-password`, `--ckan-api-key`, `--s3-access-key` and `--s3-secret-key` masked, user and host, Federation URL) and followed by everything the run printed, without colour codes. Re-runs append. A failure ends with `install log: <path>`. `--log-file <path>` writes it elsewhere and `--log-file /dev/null` turns it off; a log that cannot be written is reported and the run carries on. What the terminal shows, on stdout and stderr, is unchanged. New tests in `install/tests/test_install_log.py`. Verified with a real install of an Endpoint on this machine (Docker build included): the log held the header, the build output and the health check, without colour codes, and a failing run against a port already in use ended with the log's path on screen and in the file (#374).

## [0.34.58] - 2026-10-20

### Fixed
- **An unattended run reported NetBird not joined on a machine already connected to it.** With 0.34.57 a new installation joins NetBird by default; run with `--yes` or without a terminal on a host already in NDP's network (another Endpoint on it had joined), the installer said it needed `sudo` and could not ask for the password, and wrote `NETBIRD_ENABLED=False`. It checked for passwordless `sudo` before looking at the existing connection, which needs no `sudo`. It now reads the connection first (`netbird status` as the user, through `sudo` only if that fails) and only requires `sudo` to install or join. New test in `install/tests/test_netbird_affinities.py`. Verified on a host already connected to NetBird: re-running the installer unattended on a second Endpoint recorded the connection (`NETBIRD_ENABLED=True`, the NetBird address, reported in its metrics), with the rest of its `.env` unchanged (#367).

## [0.34.57] - 2026-10-20

### Changed
- **New installations join NDP's NetBird network by default.** Since 0.34.55 the installer only joined with `--netbird`, and the command the platform's create-endpoint page generates does not pass it, so an Endpoint installed from the website never joined and was never asked for what joining needs. A new installation (a checkout with no `.env` and no install state) now joins without the flag, taking the management URL and the setup key from the Federation as `--netbird` does. Joining never stops it: when the Federation gives no management URL or key, `sudo` would need a password nobody can type, or nothing can be asked, the installer says why it did not join and how to join later, and carries on; the next run tries again. `--no-netbird` turns it off and is remembered. `--netbird` keeps stopping the installation when it cannot join. An Endpoint installed before, with nothing recorded, keeps what it had when re-run to upgrade: it only joins with `--netbird`. New tests in `install/tests/test_netbird_affinities.py`. Verified on a real host: an Endpoint registered from ndp-test.sdsc.edu against the test Federation and installed without `--netbird` installed the NetBird client, joined NDP's network (management and signal connected, NetBird address reported in its metrics), and its owner created a dataset that reached Affinities; re-running the installer on an Endpoint installed with 0.34.56 left its `.env` and install state byte for byte as they were and never mentioned NetBird (#363).

## [0.34.56] - 2026-10-12

### Added
- **`--netbird` fetches the setup key from the Federation.** With 0.34.55 the person installing had to supply the NetBird setup key, which they should not need to know. Federation 1.12.10 hands it to the owner of a configuration (`GET /ep/{config_id}/netbird`, sci-ndp/ndp-federation#124); with `--netbird` and a configuration id the installer now asks for the owner's NDP access token (hidden, or `--ndp-token-file <path>` for unattended runs, reusing the token already given for the remembered settings) and fetches the key there. It says why when the Federation refuses (401, 403, 404 for an older Federation, 503 when it has no key) and falls back to `--netbird-setup-key-file` or a hidden prompt. The token and the key only touch private temporary files, removed after use. Without `--netbird` nothing changes: for five option combinations the installer renders the same settings as 0.34.55. New tests in `install/tests/test_netbird_affinities.py` (stand-in Federation with an owner-only route). Not exercised against the real Federation: that needs a real NDP token owning a configuration, on the first real install with `--netbird` (#361).

## [0.34.55] - 2026-10-12

### Added
- **The installer joins NDP's NetBird network and turns Affinities on (`--netbird`, `--affinities`).** Every Endpoint is meant to be on the NetBird network and have the Affinities integration on, but the installer did neither: it never installed or joined NetBird and always wrote `AFFINITIES_ENABLED=False`. Both are opt-in and remembered for re-runs, and both take their URLs from the Federation configuration (Federation 1.12.9, sci-ndp/ndp-federation#122), so nothing is fixed in the installer. `--netbird` uses the native client on the host (installed with NetBird's official script when missing), joins with `netbird up --management-url <url> --setup-key-file <file>` only if the machine is not connected yet, reads the setup key from `--netbird-setup-key-file` or a hidden prompt and never writes it anywhere, and records `NETBIRD_ENABLED` and the NetBird address for the metrics report; `--netbird-management-url` overrides the URL. `--affinities` sets `AFFINITIES_ENABLED`, `AFFINITIES_URL` and `AFFINITIES_EP_UUID` from the configuration's `affinities_url` and `affinities_uid`. Without the flags nothing changes: for six option combinations the installer renders the same settings as 0.34.54. New tests in `install/tests/test_netbird_affinities.py` (NetBird through a stub client). Verified for Affinities against a Federation 1.12.9 pointing at a running Affinities: an Endpoint installed with `--affinities` reported Affinities up and registered in `/ready`, a dataset created in it appeared in Affinities with this Endpoint as its source and a `hosted` link, and a re-run without the flag kept the integration on. Joining a real NetBird network was not exercised here (it needs `sudo` on the target host) (#359).

## [0.34.54] - 2026-10-12

### Fixed
- **A second instance installed over the first instance's CKAN.** With `--instance <name>` (0.34.53) and a CKAN installed by the installer, the second Endpoint used the same folder, `<parent>/ndp-ckan`: it rewrote that CKAN's `.env` (sysadmin, site URL, ports) and restarted it, so both Endpoints shared the first one's CKAN, reconfigured. A named instance now installs its CKAN into `<parent>/ndp-ckan-<name>` (its own Compose project, containers and volumes) and, unless the CKAN ports are given, on free ports, also without the interactive questions; the ports are kept in `.env.install-state` with the others. Without `--instance` nothing changes: for six option combinations, CKAN ones included, the installer renders the same settings as 0.34.53. New tests in `install/tests/test_instances.py`. Verified next to a running Endpoint with its own installer-made CKAN (8002, CKAN on 8443): `--instance ck --backend ckan` installed a second complete Endpoint (8064) with its own CKAN (8444); each kept its data apart; the first CKAN's `.env` and its containers' start times did not change; re-running the second installer reused its own CKAN (#357).

## [0.34.53] - 2026-10-12

### Added
- **Several Endpoints on one host: `install.sh --instance <name>`.** A second installation could not start next to a running Endpoint, even on another port: `docker-compose.yml` fixed every container name and the bundled services' host ports, and the installer's port check only knew a container named `ndp-ep-api`. Container names are now `${EP_INSTANCE:-ndp}-…` and the bundled services publish on `${MONGODB_HOST_PORT:-27018}`, `${MINIO_HOST_PORT:-9002}`, `${MINIO_CONSOLE_HOST_PORT:-9003}`, `${KAFKA_HOST_PORT:-9094}`, `${KAFKA_INTERNAL_HOST_PORT:-9095}` and `${KAFKA_UI_HOST_PORT:-8081}`. With `--instance <name>` the installer writes `EP_INSTANCE`, `COMPOSE_PROJECT_NAME=ndp-ep-<name>` and free host ports for the bundled services it starts to `.env`, keeps the instance and the ports in `.env.install-state` so a re-run upgrades the same Endpoint without moving them, refuses to rename an installed checkout (that would start a new project with empty volumes), and from the web installs into `~/ndp-ep-<name>`. Without `--instance` nothing changes: the default Compose configuration is identical, and for six combinations of options the installer renders the same settings as 0.34.52. New tests in `install/tests/test_instances.py`. Verified on one host next to a running Endpoint on 8002: `glsr` (MongoDB and MinIO) on 8062 and `t2` (MongoDB) on 8063 ran at the same time with their own containers, ports (MongoDB on 27018 and 27019) and data, re-running `glsr`'s installer upgraded it in place keeping its ports and data, and the Endpoint on 8002 was not touched. Documented in `docs/operations.md` (#355).

## [0.34.52] - 2026-10-10

### Fixed
- **The UI offered "+ New → Kafka topic" where it could not work.** The entry was shown whenever Kafka was enabled, but `POST /kafka`, which its form calls, is only mounted when the Endpoint has a local catalog. On an Endpoint with Kafka and no local catalog the "+ New" menu held only that entry, and saving it answered 404. The entry now also needs a local catalog, and Kafka alone no longer shows the "+ New" menu. New tests in `ui/src/components/Navigation.test.js`. Verified with Endpoints with `LOCAL_CATALOG_BACKEND=none` and Kafka enabled, signed in as admin: with 0.34.51 the navigation showed "New" with only "Kafka topic" (and `POST /kafka` answered 404); with this version it shows no "New" menu (#346).

## [0.34.51] - 2026-10-10

### Fixed
- **On a MongoDB catalog, a duplicate name was a 400 instead of being handled like CKAN.** The services recognise CKAN's "That URL is already in use" / "That name is already in use" text: `POST /dataset` (and publish) retry with a timestamp suffix and return a warning, and `POST /services` and `POST /kafka` answer 409. The MongoDB repository raised "Package with name '…' already exists" instead, so on a MongoDB catalog all three answered 400 and nothing was renamed. It now raises CKAN's text. Tests in `tests/repositories/test_mongodb_repository.py`, including the rename through `create_general_dataset`. Verified against MongoDB-backed Endpoints: with 0.34.50 a second `POST /dataset`, `POST /services` and `POST /kafka` with the same name each answered 400; with this version the dataset was saved as `radar-<timestamp>` with the warning, and the service and Kafka topic answered 409 (#344).

## [0.34.50] - 2026-10-09

### Fixed
- **The installer stopped when remembered settings held an S3 endpoint and the bundled MinIO was chosen.** Remembered settings from the Federation can include the endpoint of an S3 service an earlier run used. Choosing "MinIO, installed alongside the Endpoint" left that endpoint set, so the installer took the existing-S3 path with no keys and stopped with "--s3-endpoint requires --s3-access-key and --s3-secret-key". Choosing MinIO now clears it, as choosing a catalog already clears the other catalog's URL. New test `install/tests/test_remembered_s3_choice.py`, which drives the installer on a pseudo-terminal against a stand-in Federation. Verified with the full installer in clean copies of the repository, answering the prompts on a terminal, against a stand-in Federation holding `want_s3=yes` and an S3 endpoint: the previous version stopped with that error; this one wrote `S3_ENDPOINT=minio:9000` and the MinIO settings and chose the `s3` profile. The line references in `docs/architecture/` follow the four new lines (#345).

## [0.34.49] - 2026-10-09

### Fixed
- **A new S3 URL was ignored when updating an S3 resource.** `PUT` and `PATCH /s3/{id}` with a new `resource_s3` answered 200 "S3 resource updated successfully" but the stored URL stayed the same, with either catalog backend: the services found the dataset's S3 resource and then did nothing. They now set its URL through the repository's `resource_patch`. The existing tests in `tests/test_s3_update_service.py` now check that the URL is written. Verified with a MongoDB-backed and a CKAN-backed Endpoint: `PUT` and then `PATCH` each changed the stored URL; on an Endpoint without this change both answered 200 and the URL stayed the original one (#349).

## [0.34.48] - 2026-10-09

### Fixed
- **URL, S3 and Kafka resources could not be updated on an Endpoint with the MongoDB catalog.** They are created in the configured local catalog, but `PUT`/`PATCH` on `/url/{id}`, `/s3/{id}` and `/kafka/{id}` with `server=local` passed `ckan_settings.ckan` to the update services, so the update was sent to the CKAN at `CKAN_URL` whatever `LOCAL_CATALOG_BACKEND` said. With MongoDB and no CKAN every such update answered 400 "Pre-CKAN server is not configured or unreachable.". The routes now pass no CKAN instance for `server=local`, and the URL and Kafka update services, like the S3 and service ones, then use `catalog_settings.local_catalog`; `server=pre_ckan` still goes to Pre-CKAN. Changing a URL resource's address now goes through the repository's `resource_patch`, which keeps the resource's other fields. New tests in `tests/test_update_resources_local_catalog.py`. Verified against an Endpoint with a MongoDB catalog and no CKAN: before, `PUT /url/{id}` and `PATCH /url/{id}` answered 400; with this version `PUT` and `PATCH` on a URL, an S3 and a Kafka resource each answered 200 and MongoDB held the new title, notes, URL and Kafka topic (#343).

## [0.34.47] - 2026-10-08

### Fixed
- **Re-running the installer to upgrade stopped on the Endpoint's own port.** Before starting, the installer fails when the Endpoint's port is in use. Re-running it on a running Endpoint — the documented way to upgrade or reconfigure one — always found that port held by the Endpoint's own `ndp-ep-api` container, the one `docker compose up -d --build` replaces, and stopped with "Port … is already in use by container 'ndp-ep-api'". The check now lets the port through when it is held by the `ndp-ep-api` container started from this same checkout (its Compose working directory), and says that container will be replaced; anything else holding the port, including an Endpoint started from another checkout, still stops the installer. New tests in `install/tests/test_port_in_use.py`. Verified by re-running `install.sh --backend ckan --yes` with the Endpoint running on port 8002: it rebuilt and recreated the container and the Endpoint came back healthy (#332).

## [0.34.46] - 2026-10-08

### Fixed
- **Approving an access request failed with 503 on every Endpoint the installer made.** Approval added the user to a group named after `AFFINITIES_EP_UUID` and assigned the role on it, and answered 503 "Endpoint UUID is not configured" when the variable was empty — which the installer always leaves it. The group that controls access to a registered Endpoint is the one the Federation creates for it, `ndp_ep/ep-<config-id>`, which the installer writes to `GROUP_NAMES` and which the access gate and the role names already use. Approval now grants membership, and for writer and admin the role, on the first `GROUP_NAMES` entry, and falls back to `AFFINITIES_EP_UUID` only when there is none; with neither it still answers 503, naming both settings. New tests in `tests/test_access_request_group.py`. Verified end to end against a stand-in AAI API, with the Endpoint configured as the installer leaves it: the released 0.34.45 answered 503; this version answered 200, the AAI received `/group/add-user` and `/role/assign` (writer) for `ndp_ep/ep-123` with the administrator's token, and the user, holding that group and role, entered the Endpoint as writer where before approval they got 403. Not yet confirmed against the production AAI API (#325).

## [0.34.45] - 2026-10-08

### Fixed
- **With `ROOT_PATH` set, trailing-slash redirects dropped the prefix.** The nginx configuration `entrypoint.sh` generates stripped `ROOT_PATH` before proxying to uvicorn, so FastAPI built its redirect for a route requested without its slash from the bare path: `/ep-test/status` redirected to `/status/`, which nginx does not route to the API, and the client got 404. nginx now passes the full path and FastAPI's `root_path` — already set from `ROOT_PATH` — removes the prefix to route it, which is how it builds URLs that keep it. The `/api/` alias forwards `${ROOT_PATH}/api/x` as `${ROOT_PATH}/x`. Nothing changes without `ROOT_PATH`. Verified with a built image with and without `ROOT_PATH`: the API, `/docs` and its `openapi.json`, the UI and the `/api/` alias answer, redirects keep the prefix and the port and lead to 200, and the container healthcheck on uvicorn stays healthy (#320).

## [0.34.44] - 2026-10-08

### Fixed
- **`test_all_endpoints.py` skipped tests silently and failed its cleanup.** The script that exercises every route of a running Endpoint stored the id returned by `POST /url`, `/s3` and `/services` under one key and looked for it under another, so the URL, S3 and service update tests never ran; it read `object_key` from an upload response whose field is `key`; and it deleted the organization without the token that route requires since 0.34.33. It also counted routes of features the Endpoint had switched off — JupyterLab, S3 — as failures, since those routes are not mounted. Each is fixed, and the script now reads `GET /status/` and skips the tests of a disabled feature with the reason. `EP_BASE_URL` and `EP_TOKEN` select the Endpoint and the token. Verified against a local Endpoint with a CKAN catalog: 39 passed, 0 failed, 3 skipped (was 35 passed, 4 failed); with S3 enabled next to the bundled MinIO, 50 passed and 0 failed (#322).

## [0.34.43] - 2026-10-08

### Fixed
- **Trailing-slash redirects dropped the Endpoint's port.** A request without the trailing slash a route expects — `/status`, `/s3/buckets`, `/docs/` — gets a 307 from FastAPI, which builds the target from the `Host` header nginx forwards. The configuration `entrypoint.sh` generates forwarded `Host $host`, which carries no port, so on an Endpoint published on 8002 the redirect pointed at `http://localhost/status/` and any client that followed it hit port 80 and failed. nginx now forwards `$http_host`, which keeps the port. `tests/test_entrypoint_nginx.py` checks every proxied location in the generated configuration. Verified with a built image: `/status` now redirects to `http://localhost:8010/status/` and following it answers 200. With `ROOT_PATH` set, the same redirects keep the port but still lose the prefix; that is tracked separately in #320 (#319).

## [0.34.42] - 2026-10-08

### Fixed
- **`GET /ready` reported Kafka down, and the Endpoint unhealthy, whenever Kafka was enabled.** The check imports `kafka-python`, which was not in `requirements.txt`, so with `KAFKA_CONNECTION=True` every readiness probe answered 503 with `"No module named 'kafka'"` even with the broker up — an orchestrator relying on the probe would never send such an Endpoint traffic. `kafka-python>=3.0` is now a dependency. Adding it surfaced a second failure: kafka-python 3 renamed the `api_version_auto_timeout_ms` option the check passed, and refuses unknown options, so the check is updated to `bootstrap_timeout_ms`. New tests in `tests/test_kafka_readiness.py` check that the client is installed, that a reachable broker reads as up and an unreachable one as down, and that every option passed to the producer exists in the installed library. Verified against the bundled Kafka: `/ready` answers 200 with Kafka up, and 503 with Kafka down once the broker is stopped (#317).

## [0.34.41] - 2026-10-08

### Removed
- **`nginx.conf`, which was copied into the image but never used.** `Dockerfile.allinone` copied it to `/etc/nginx/sites-available/default`, and `entrypoint.sh` overwrote that file on every start with the configuration it generates from `ROOT_PATH`. The copy described an older setup — no `ROOT_PATH`, a redirect that dropped the published port, no `/api/` alias — and so misled anyone reading the repository to learn how the container serves the API and the UI. The file and its `COPY` line are removed; `entrypoint.sh` is the one place the nginx configuration lives. Verified by building the image and running it with and without `ROOT_PATH`: the API, the UI, `/docs` and the `/api/` alias answer, `/ui` redirects with the port kept, and `nginx -t` passes (#315).

## [0.34.40] - 2026-10-08

### Fixed
- **The installer silenced its own errors after probing a port that was in use.** Each of the three port probes — the busy-port check before starting, the CKAN port check, and `port_free`, which suggests free ports in an interactive run — was followed by `exec 3>&- 2>/dev/null`. The probe opens its descriptor inside a subshell, so there was nothing to close, and the line's one lasting effect was to send stderr to `/dev/null` for the rest of the run. Re-running the installer while an Endpoint was up therefore stopped with status 1 and no message, and an interactive install on a machine where the default port was taken lost every later warning and error. The lines are removed. New tests in `install/tests/test_port_in_use.py` probe a listening port and check that stderr still works, and run the whole installer against a busy port; both fail against the previous code. Verified by re-running the installer next to a running Endpoint: it now stops with "Port 8002 is already in use by container 'ndp-ep-api'" (#313).

## [0.34.39] - 2026-10-08

### Fixed
- **With the MongoDB catalog, datasets lost their tags, groups, privacy flag, licence and version when created, and tags could not be searched.** `POST /dataset` passes all of them to the repository, but `MongoDBRepository.package_create` built the stored document from a fixed list and dropped the rest — so a dataset created as private was stored without the flag, and the CKAN backend kept what MongoDB lost. They are now stored, with CKAN's defaults when absent: `tags` and `groups` as empty lists and `private` as false. Separately, the full-text index was declared on `tags`, but tags are stored the way CKAN returns them, `[{"name": ...}]`, and a text index only reads strings, so no search ever matched a tag; it is now declared on `tags.name`. An existing catalog already has the old index under the same name, which MongoDB would refuse to redefine, so the repository replaces an index whose fields differ instead of failing to start. Verified with a real MongoDB holding the old index: the Endpoint started, the index was rebuilt on `tags.name`, a dataset created with tags, `private`, a licence and a version was stored with all of them, and a search for one of its tags found it (#311).

## [0.34.38] - 2026-10-08

### Fixed
- **Every Endpoint sent four metric reports per interval and raced to create the `services` organization at startup.** The image runs four uvicorn workers and each ran the FastAPI lifespan, so the metrics loop ran four times — four identical reports, timestamped within the same second, every interval — and four workers checked for and created the local catalog's `services` organization at once, which on a fresh catalog left a CKAN 500 and "Group name already exists" errors in the log of every new Endpoint. Anything the Federation counts from reports was four times too high. The once-per-Endpoint work now runs in one worker only: the worker holding an exclusive lock on a file in the container's temporary directory (`api/tasks/leader.py`) creates the organization and reports metrics, and the others wait to take over. The lock belongs to the process, so when that worker stops for any reason another becomes the leader. Verified in a running container against a local Federation: one report per interval instead of four, one organization check at startup, and after the leading worker was killed its replacement took over and reports continued once per interval. New tests in `tests/test_leader.py` cover the lock, the takeover, four processes electing exactly one leader, and the lifespan starting the loop once (#309).

## [0.34.37] - 2026-10-08

### Fixed
- **An Endpoint installed against a non-production Federation reported its metrics to production.** `install.sh` uses `--env test` or `--federation-url` to register and to fetch the configuration, but never wrote `METRICS_ENDPOINT`, so the rendered `.env` kept `example.env`'s production value. An Endpoint registered with the test Federation was therefore never seen as alive there, while production received reports from an Endpoint it had no configuration for. The installer now writes `METRICS_ENDPOINT=<federation-url>/metrics/` for whichever Federation the run was pointed at — production when nothing is chosen, as before. New tests in `install/tests/test_metrics_endpoint.py` run the installer against a Federation served from the test itself and fail against the previous code. Verified with a full installation against a local Federation: the Endpoint's reports arrived there and it was listed as alive (#307).

### Backwards compatibility
- Existing installations keep their `.env` until the installer is run again. A deployment pointed at a Federation by a URL only the host can resolve (for example `localhost`) now posts metrics to that URL from inside the container, where it does not resolve; use an address the container can reach.

## [0.34.36] - 2026-10-07

### Removed
- **The dataset update service and model that only the removed `PUT /dataset` route used.** 0.34.35 removed `api/routes/update_routes/put_dataset.py`, the duplicate `PUT /dataset/{dataset_id}` that never ran, and left behind the two modules nothing else imports: `api/services/url_services/update_dataset.py` and `api/models/update_dataset_model.py` (`DatasetUpdateRequest`, `CKANResource`). They still had their own tests, which made a second, divergent copy of the dataset update logic look live. Both modules are removed, along with `tests/test_update_dataset_service.py` and `TestUrlDatasetUpdatePath` in `tests/test_ndp_identity_extras.py`, which covered only them. The protection that last test checked — the creator hash cannot be forged on update — is still checked on the update path that runs, by `TestGeneralDatasetUpdatePaths`. Verified against a running Endpoint with a local CKAN catalog: it starts cleanly, and `PUT` and `PATCH /dataset/{id}` and `PUT /url/{id}` update as before (#303).

### Backwards compatibility
- No behaviour changes: nothing called the removed code.

## [0.34.35] - 2026-10-07

### Fixed
- **Swagger documented the wrong `PUT /dataset/{dataset_id}`.** `api/main.py` mounted it twice: `put_general_dataset` through `update_router`, and `put_dataset` as a separate router right after. Requests always reached the first, but the later registration overwrote it in the OpenAPI schema, so Swagger showed the handler that never ran — summary "Update Dataset Endpoint", with a `DatasetUpdateRequest` body that lists `groups`, which is not accepted, and leaves out `name`, `owner_org`, `private`, `license_id` and `version`, which are. The unreachable route was also guarded only by `get_current_user`, so a change in include order would have let any signed-in user with no role overwrite datasets. `put_dataset.py` and its include are removed; `PUT /dataset/{dataset_id}` behaves exactly as it did, and the schema now describes it. `tests/test_put_dataset_route_unique.py` imports the app with a local catalog enabled and checks what the schema documents for the route; it fails against the previous code. Verified against a running Endpoint with a local CKAN catalog (#301).

### Backwards compatibility
- No behaviour changes: the removed route never ran. Generated clients built from the old schema were sending the documented body, which the real handler accepts except for `groups`.

## [0.34.34] - 2026-10-07

### Removed
- **`DELETE /resource/{resource_id}`, which could never be reached.** `api/routes/resource_routes/resource_by_id.py` declared it to delete a resource by id, but `DELETE /resource/{resource_name}` in `delete_routes`, which deletes a dataset by name, has the same path pattern and is registered first, so Starlette always matched that one. Since the route was added in December 2025, deleting a resource by its id answered 404 "Resource not found" and left the resource in place, while the OpenAPI schema documented both operations. Its unit tests passed only because they called the handler function directly. The route and those tests are removed; `DELETE /resource/{resource_name}` keeps doing what every client has actually been getting, and a single resource is deleted with `DELETE /dataset/{dataset_id}/resource/{resource_id}`. A new test asserts that only one `DELETE /resource/{...}` is registered, and fails against the previous code. Verified against a running Endpoint with a local CKAN catalog (#299).

### Backwards compatibility
- No behaviour changes: the removed route never ran. The schema stops advertising an operation that did not work.

## [0.34.33] - 2026-10-07

### Fixed
- **The delete routes accepted requests without a token.** `DELETE /resource`, `DELETE /resource/{resource_name}`, `DELETE /organization/{organization_name}` and `DELETE /dataset/{dataset_id}/resource/{resource_id}` declared no dependency on `get_user_for_write_operation`, which every other write route uses, so anyone who could reach an Endpoint with a local catalog could delete its datasets and resources — and, because `DELETE /organization/{name}` cascades by default, remove an organization together with every dataset in it, all with a single anonymous request. It was easy to miss: the generated OpenAPI schema marks every route as requiring a bearer token, `/health` included, and Swagger sends the token everywhere once "Authorize" is clicked, so these calls looked protected; the existing tests call the handlers directly, which bypasses dependency injection. The four routes now require the writer tier, the same as creating or updating. New tests in `tests/test_delete_routes_auth.py` drive them through real HTTP requests, and fail against the previous code. Verified against a running Endpoint with a local CKAN catalog: without a token every route answers 401 and nothing is deleted; with a writer token they behave exactly as before. The same routes exposed as MCP tools through `/mcp` are covered by the same guard (#297).

### Backwards compatibility
- A client that deleted without sending a token now gets 401. The bundled UI is unaffected, since it sends the bearer token on every request.

## [0.34.32] - 2026-10-02

### Fixed
- **Re-running the installer silently reinstalled the previous version.** When it found a checkout from an earlier run it updated that instead of cloning again, with `git checkout <ref>` followed by `git reset --hard origin/<ref>`. Both fail for a tag — a shallow fetch leaves it in `FETCH_HEAD` without writing `refs/tags/`, and `origin/<tag>` never existed at all, that namespace being for remote-tracking branches — and `|| true` hid both, so the run carried on against whatever was already on disk. An operator upgrading saw a successful installation of the version their machine had happened to see first, with nothing to suggest otherwise. It is also what defeated the release pin in the platform's `setup.sh`, whose whole purpose is that an installation gets a known version. The installer now checks out `FETCH_HEAD`, which is what was actually fetched and works for a tag and a branch alike, and re-clones when a checkout cannot be moved rather than reusing one that is not what was asked for.

## [0.34.31] - 2026-10-02

### Fixed
- **Installing with S3 enabled failed for everyone, because the bundled MinIO can no longer be pulled.** `docker-compose.yml` ran `minio/minio:latest`, and those images were deleted from Docker Hub in September 2026; repointing to `quay.io/minio/minio` worked for about a fortnight before Quay stopped serving them to unauthenticated pullers too. No tag survived either registry, so there was nothing to pin back to, and an install that answered yes to object storage died with `pull access denied for minio/minio` — after CKAN had been installed and the `.env` written, wasting the entire run. The bundled server is now `pgsty/silo`, a community fork that keeps MinIO's S3 API, its `MINIO_*` variables and its `server` command, so the compose service, the credentials, the ports and even the health check are unchanged. Verified by bringing it up through this repository's own compose file and exercising it with this Endpoint's own S3 client: connect, create a bucket, round-trip an object, remove it. It is pinned rather than tracking `latest`, since what this fixes is an image outside our control changing underneath installations. A deployment pointed at its own object storage with `--s3-endpoint` was never affected.
- **The installer sandbox could not run on Windows, which is the platform that needs it most.** `install/tests/sandbox.sh` is the only way to exercise the installer without a spare machine, and from Git Bash it died at once with `bash: C:/Program Files/Git/opt/ep-api/install/install.sh: No such file or directory`. MSYS rewrites any argument that looks like an absolute POSIX path into a Windows one before handing it to `docker exec`, so the container was asked for a path that only means anything on the host — an error naming something nobody had written, in the same family as the CRLF entrypoint of 0.34.27. The script now disables that rewriting, which is read only by MSYS and inert on Linux and macOS.

## [0.34.30] - 2026-10-02

### Added
- **The installer accepts the arguments the platform actually sends.** The create-endpoint page builds its command from a deployment variable whose production value is `bash <(curl -s .../setup.sh) --config_id`, with the configuration id appended and `--env test` added on a test deployment. None of those spellings were understood here: the parser ends in `fail "Unknown option: $1"`, so pointing the platform at this installer would not have degraded an installation, it would have killed it on its first line. `--config_id` and `--federation_url` are now accepted alongside the hyphenated spellings, and `--env prod|test` selects the Federation by name — production, or `https://federation.ndp.utah.edu/test` — while an explicit `--federation-url` still wins, which is how the script being replaced resolved the two. An unknown environment is refused by name rather than quietly treated as production, because an operator who meant the test Federation must not register against the real one, where registering creates a real Keycloak client. The installer now also prints the Federation URL it resolved to before it does anything, so choosing one by name does not hide which one a run is about to register against.
- **The installer asks its questions when there is a configuration id, which is how almost every Endpoint is installed.** The whole questionnaire sat behind `[[ -z "$config_id" ]] && interactive`, so the platform's flow — which hands the operator `--config_id <id>` and nothing else — asked nothing at all. A registration answers eleven things, and the catalog is not one of them, so everything the questionnaire covers took its default in silence: `LOCAL_CATALOG_BACKEND=none` above all, meaning an Endpoint installed from the platform had nowhere to store a dataset and had never been offered the choice. Object storage, access requests, the authentication service URL and the ports went the same way. The questions that only make sense without a configuration id were already guarded individually inside the block, so they still are.
- **Those answers can be remembered in the Federation.** They used to live only in the local `.env.install-state`, so reinstalling on another machine meant answering from memory. With a configuration id the installer now offers to store them under it, through the settings routes added in `sci-ndp/ndp-federation#100`, and reads them back on a later run as the defaults for the same questions. It is opt-in: accepting asks for the operator's NDP access token — in this flow registration happened in the browser, so the installer never sees one — and declining asks for no token, sends nothing and leaves the run exactly as it was. Only answers travel; credentials do not, and `install/remembered_settings.py` is the list of what does. A Federation that cannot be reached, or that does not offer the routes yet, is reported and the installation continues, and a run that finds nothing stored says so rather than claiming to have restored settings that do not exist — which is what every operator would have been told today, since the Federation in production does not have the routes.

### Fixed
- **The test suite read the developer's `.env`, so its result depended on the machine it ran on.** Every settings class in `api/config/` declares `env_file: ".env"`, and `patch.dict(os.environ, {}, clear=True)` only clears the environment — the file is still loaded. `tests/test_publi_env.py::test_public_variable_default` therefore asserted a default of `True` against a development `.env` carrying `IS_PUBLIC=False` and failed, while passing in CI where no `.env` exists, so the local run could not be trusted as the gate it is meant to be. The three tests in that file now build their settings with `_env_file=None`, which is what "the environment variable is not set" has to mean, and a new test writes a `.env` in a temporary directory so the trap is covered rather than merely avoided.
- **Three service-creation tests were making a real network call and spending 21 seconds each on it.** `POST /services` registers the service in Affinities, and `TestCreateServiceRoute` never stubbed that client, so with `AFFINITIES_ENABLED=True` in a developer's `.env` each successful creation waited out a connect timeout against the configured Affinities. The assertions passed regardless, because the registration path is non-blocking and swallows a failed call, so nothing reported that the test had left the process at all. The class now stubs the client for every test in it. Together with the fix above, the suite goes from 1437 passed with 1 failure in roughly 100 seconds to 1439 passed in 12, and gives the same answer whether or not a `.env` is present.

### Changed
- `install/README.md` documents `--env` and the underscore spellings and why they exist, the remembered settings, and that the questions are now asked whether or not there is a configuration id.

### Backwards compatibility
- A non-interactive run is unaffected: the questions are still behind `interactive`, so `--yes` and a pipe behave as before, and `--backend`, `--s3` and `--access-requests` still decide without asking. What changes is that an interactive run with a configuration id now asks rather than silently defaulting — which is the point, but it does mean such a run is no longer unattended unless `--yes` is passed.
- Nothing is sent to the Federation unless the operator accepts, and a refusal or an older Federation costs the remembered answers, never the installation.
- Additive. Every documented spelling behaves exactly as before, the default Federation is unchanged, and an option the installer does not know is still refused. The only new output is one line naming the Federation URL.
- Test-only. No application code, configuration or documented behaviour changed.

## [0.34.29] - 2026-09-28

### Fixed
- **A refused Affinities relationship was swallowed, and the affinity triple was built on top of it anyway.** Registering a dataset or a service in Affinities is three calls: the record, a relationship tying it to this endpoint, and an affinity triple over the pair. The relationship's result was discarded, so the triple was created whether or not the link existed, naming an endpoint Affinities could not resolve. Nothing said so: the only trace was a bare `Affinities request failed: POST .../dataset-endpoints - Status 404` that named neither the endpoint UUID nor the setting behind it, the response to the caller reported the registration as successful, and the dataset kept the `ndp_affinity_uuid` extra as if it had been attributed. The trigger is `AFFINITIES_EP_UUID`: the value is issued by Affinities when the endpoint is registered there, this Endpoint has no way to register itself, and the setting was never checked against anything — so a value copied from another instance, or simply mistyped, failed on every single write and nowhere else. The triple is now created only when the relationship succeeded, a refused link is logged at error level naming the record, the endpoint UUID and the setting to look at, and the skipped triple is logged as well.
- **`GET /ready` said nothing about Affinities, including whether it knows this endpoint at all.** The readiness report covered the local catalog, pre-CKAN, MinIO and Kafka, so an Endpoint whose Affinities UUID was wrong looked entirely healthy while everything it registered was being recorded attributed to nobody. There is now an `affinities` entry reporting whether Affinities answered and, separately, whether it knows `AFFINITIES_EP_UUID`, with a `detail` explaining how to fix an endpoint it does not have.

### Changed
- `docs/affinities-integration.md` now documents the affinity triple, which was missing from both registration walkthroughs, and states that non-blocking is not silent: a refused link is an error in the logs and a visible entry in `GET /ready`, not something the caller is told about. Its troubleshooting section leads with the new readiness entry, and the connection test no longer suggests `GET /endpoints/`, which does not exist in the Affinities API — the route is `GET /ep`.

### Backwards compatibility
- Nothing that used to succeed is refused. Registration stays non-blocking and still returns the UUID Affinities assigned even when the link failed, because that UUID is the only reference back to the record that was created, and the caller stores it as `ndp_affinity_uuid`. What changes is that no affinity triple is created for an unlinked record, which is the case that was producing triples pointing at a relationship that does not exist.
- The new `affinities` entry in `GET /ready` is reported but deliberately excluded from the readiness verdict, so no deployment starts answering 503 because it has the integration enabled. An unknown endpoint UUID is likewise a detail rather than a failure. Nothing reads from Affinities to serve a request, and pulling a container out of rotation over it would stop the catalog for a system that serves no traffic.
- The readiness probe result is cached for 30 seconds and its timeout capped at 5, so an unreachable Affinities costs one slow probe per window instead of one per call. A configuration change can therefore take up to 30 seconds to show up in `GET /ready`.

## [0.34.28] - 2026-09-24

### Fixed
- **A publish the staging catalog refused was reported as an internal error, sometimes with no reason at all.** Everything that went wrong past the two recognised cases became a bare `Exception`, which the route answered with 500 and the message `str(exc)` produced. For `ckanapi` that is the response body when there is one, but `str(NotAuthorized())` is the string `"None"` — so a wrong or missing `PRE_CKAN_API_KEY`, the likeliest misconfiguration, reached the operator as `Error creating dataset in PRE-CKAN: None` with a 500, indistinguishable from the Endpoint itself breaking. Failures are now classified by the exception type the catalog raised rather than by matching English text: a refused write answers **403**, a rejected payload **400**, and anything else **502**, since an unreachable or failing remote catalog is not this Endpoint erroring. Every message names the exception class, so a failure stays identifiable when its body is empty, and the explanation about an unset `PRE_CKAN_ORGANIZATION` still reaches the bare refusal, which is the case they occur in together. The name-collision retry keeps matching on CKAN's wording, because that reason is genuinely only in the message text.

### Backwards compatibility
- A failed publish can now answer 403, 400 or 502 where it previously always answered 500; a client that treats any non-2xx as a failure is unaffected, one that specifically tests for 500 needs updating. Successful publishes, the name-collision retry and its warning are unchanged.

## [0.34.27] - 2026-09-24

### Fixed
- **On Windows the image built with a CRLF entrypoint and the container could not start.** Git for Windows defaults to `core.autocrlf=true`, and with no `.gitattributes` in the repository `entrypoint.sh` landed in the working tree with CRLF endings. The image is built from the working tree, so the kernel read the shebang as `/bin/sh
`, which does not exist, and every start died with `exec /app/entrypoint.sh: no such file or directory` — an error that names the script rather than the interpreter and so reads as a missing file. The container restart-looped until the file was converted by hand. `install/install.sh` and `install/tests/sandbox.sh` had the same exposure. A `.gitattributes` now pins shell scripts to LF whatever the platform sets, and normalises text files so the class of problem does not return.
- **Publishing failed with an unexplained authorization error when `PRE_CKAN_ORGANIZATION` was empty.** With that setting unset, a promoted dataset keeps the organization it has locally — usually `services` — and the staging catalog's credentials are normally scoped to an organization of their own, so every publish was refused with "Access denied: User … not authorized to add dataset to this organization". Nothing connected that to an empty setting: the error named a user the operator never chose and an organization they never typed, while `GET /ready` reported the staging catalog as healthy, because it checked the URL and the API key but not the organization. An Endpoint installed before 0.34.8, when the installer began writing the value, was still in the field unable to publish for exactly this reason. Now `GET /ready` reports `organization_configured` alongside the connection, publishing logs a warning before sending a dataset with the setting empty, and an authorization refusal in that state carries the explanation: the dataset kept its local organization, those credentials are usually not allowed to write there, and setting `PRE_CKAN_ORGANIZATION` is what fixes it.

### Backwards compatibility
- No application code changed. An existing Windows checkout picks the rule up with `git add --renormalize .` or a fresh checkout; on Linux and macOS nothing changes, since those files were already LF.
- Nothing is refused that used to succeed. An empty setting is still allowed, because deployments whose staging catalog holds the same organizations publish fine without it; it is reported and explained, not enforced. `GET /ready` gains a field on the existing pre-CKAN entry, and the failure message gains a sentence — the underlying error text and status are unchanged.

## [0.34.26] - 2026-09-24

### Fixed
- **The NDP creator hash could be overwritten through any update route.** `ndp_creator_md5` records who created a dataset — it is the MD5 of the creator's Keycloak `sub`, it travels with the dataset when it is published to Pre-CKAN, and the NDP catalog computes the same field the same way and is expected to decide on trust with it. Every update path merged extras with the incoming values winning, so `PUT /dataset/{id}` carrying `{"extras": {"ndp_creator_md5": "000...0"}}` answered 200 and left the dataset reporting a creator who never touched it; `ndp_user_id` and `ndp_group_id` could be replaced the same way. The catalog plugin deliberately restores the stored value on update, and the Endpoint now does the same: the three Endpoint-owned keys are dropped from incoming extras in all six update paths (general dataset update and patch, URL datasets, Kafka, S3 and services), while every other extra still updates normally. A dataset that carries no hash acquires none, because filling it in on update would record whoever edited last as its creator.

### Backwards compatibility
- Requests that send these three keys are no longer rejected or honoured — the keys are ignored and the stored values kept, so a client that reads a dataset and sends its extras back unchanged keeps working. Any dataset whose hash was already overwritten keeps the wrong value; the fix stops it happening again but does not restore what was lost.

## [0.34.25] - 2026-09-22

### Added
- **`MAX_STREAMS` configures the per-user derived-stream quota advertised by `GET /status/kafka-details`.** The Endpoint now returns the quota that the streaming client uses when allocating derived-stream topic names, so an operator can set a non-negative limit such as `MAX_STREAMS=25` without changing client code. An explicitly blank value means unlimited streams and is returned as `null`.

### Fixed
- **The admin console offered the Access Requests page on endpoints where the workflow is switched off.** The navigation showed **Access Requests** to every administrator, but `ENABLE_ACCESS_REQUESTS` defaults to `False` and the installer only enables it when the operator opts in, so on many endpoints the page could do nothing: every call it made returned 503 and it rendered a red error, "The access-request workflow is disabled on this deployment." That read like a fault rather than a configuration choice, and in practice sent an endpoint administrator — trying to work out why an approved user could not see their endpoint in JupyterHub — down the wrong path. `GET /status/` now reports `access_requests_enabled`, read from the same setting the routes enforce, and the navigation hides the entry unless it is `true`, the way it already hides the S3, streaming and catalog entries. When the page is reached anyway, from a bookmark or a direct link, it now explains that access requests are off on this endpoint, that access is granted directly through the endpoint's group in the identity provider meanwhile, and how to turn them on, instead of showing an error.

### Backwards compatibility
- Existing deployments that do not set `MAX_STREAMS` keep the previous quota of 10. The setting is optional, `example.env` documents that default, and only an explicitly blank value changes the behaviour to unlimited streams.
- `GET /status/` gains an `access_requests_enabled` field; nothing is removed or renamed, so existing consumers are unaffected. Endpoints running with access requests enabled see no change in the admin console.

## [0.34.24] - 2026-09-17

### Added
- **`GET /pelican/subscribe` streams Pelican file events as Server-Sent Events.** The event server notifies subscribers whenever an object appears in a Pelican namespace, but that stream existed only in the `ndp-ep` client library; the API had no way to expose it, so an Endpoint could not offer subscriptions to its own callers. The new route returns a `text/event-stream` where each notification arrives as an `event: file` message carrying the object's `name`, `url`, `size` and `mod_time`. The `url` goes straight to `/pelican/read` for the contents or `/pelican/download` for the file, which is the pipeline the route exists to enable: subscribe, then read what arrived. A `: keepalive` comment is emitted during quiet periods so a proxy does not mistake an idle stream for a dead one, and `X-Accel-Buffering: no` stops nginx holding events back until its buffer fills.
- **`GET /pelican/subscriptions` reports the upstream subscriptions the Endpoint holds**, with each one's connection state, event source, client id, listener count and how many events were dropped for slow listeners. No credential appears in it — the username is reported only as an `authenticated` flag — since any viewer on the Endpoint can read the route.
- **A caller may bring its own event server identity and credentials.** `client_id`, `username` and `password` are accepted as query parameters, and as the `X-Pelican-Event-Client-Id`, `X-Pelican-Event-Username` and `X-Pelican-Event-Password` headers, which take precedence; anything omitted falls back to the Endpoint's own configuration, so callers with an account of their own and callers without one are served by the same route. The headers exist because a query string is written to the access logs of both uvicorn and nginx, which would put a password on disk in plain text. Credentials are taken as a pair: supplying only a username is refused rather than silently borrowing the Endpoint's password, which would sign the caller in as the Endpoint under a name of their choosing.

### Changed
- The event server speaks STOMP 1.2 over a WebSocket, so `websockets` is now a dependency.

### Fixed
- **The Pelican route tests failed on any machine with group-based access enabled.** Six tests in `tests/test_pelican_routes.py` and `tests/test_pelican_read.py` simulate a user holding a role tier but no groups, and exercise the routes through `TestClient`. The read and write dependencies consult `ENABLE_GROUP_BASED_ACCESS` from the environment and, when it is on, check group membership before roles — so with that variable set in a developer's `.env` the routes answered 403 and the tests failed, while CI, where it is unset, stayed green. That is how it went unnoticed when the tests were added, until it surfaced in a contributor's full local run. The affected test classes now pin the setting off instead of inheriting it, so they test the role tiers in isolation, and a new parametrised case switches it on deliberately and asserts that a viewer outside the configured groups is refused while one inside is admitted. The suite now gives the same result whichever way a developer's `.env` sets the variable.

### Notes on the design
- **One upstream subscription per destination, fanned out to every listener.** The event server requires a unique `client-id` per subscriber: two connections sharing one are served by splitting the events between them, so each sees only a fraction. Opening a subscription per SSE caller would therefore either split the stream that way or leave an orphaned client id registered upstream on every connection. Instead the upstream is keyed by client id *and* event source: subscribers presenting the same identity share one connection and each receive every event on it, while a caller bringing its own credentials gets its own, since two identities cannot be served over a single authenticated session. The connection opens when the first listener arrives and closes when the last one leaves, so an idle Endpoint holds none at all.
- **The STOMP protocol is implemented here rather than taken from the client library.** Depending on `ndp-ep` would make the API depend on its own client SDK and pull in `pelicanfs`, which pins Python 3.11. The cost is that the wire format now lives in two repositories and has to be kept in step by hand.
- **Per-listener buffers are bounded**, unlike the client library's. A caller that stops reading must not be able to grow the Endpoint's memory without limit, so a full buffer drops its oldest event and counts it in `/pelican/subscriptions`.

### Known limitation
- **The broker is per worker process, not per Endpoint.** `Dockerfile.allinone` runs uvicorn with four workers, and each holds its own broker. Two callers relying on the Endpoint's configured client id can therefore land on different workers and open two upstream connections under one identity, which the event server serves by splitting the events between them — so each would see only part of the stream. Callers that supply their own client id are unaffected, and so is any deployment running a single worker. Fixing it properly needs the subscription to live outside the worker processes.

### Backwards compatibility
- Purely additive. Both routes sit behind the authorization added in #261 and are only mounted when `PELICAN_ENABLED` is set. Subscriptions need a client id from somewhere — the request, `PELICAN_EVENT_CLIENT_ID`, or an `AFFINITIES_EP_UUID` to derive it from — and `/pelican/subscribe` answers 503 with the reason when none is available, so an Endpoint that never configures the event server is unaffected. The other new settings (`PELICAN_EVENT_SERVER_URL`, `PELICAN_EVENT_USERNAME`, `PELICAN_EVENT_PASSWORD`, `PELICAN_EVENT_VIRTUAL_HOST`, `PELICAN_EVENT_HEARTBEAT_MS`) are optional and documented in `example.env` and `docs/configuration.md`.

## [0.34.23] - 2026-08-30

### Added
- **`GET /pelican/read` returns the contents of a Pelican object in the response body.** The Pelican integration could list objects (`/browse`, `/info`) and hand back a file to save (`/download`), but there was no way to get an object's contents inline — a caller wanting to work with the data had to write it to disk first and read it back. The new route returns the contents directly, so a subscriber can take the object referenced by an event and feed it straight into its own code. Text is returned as text; anything that is not valid UTF-8 is base64-encoded rather than refused, since Pelican namespaces hold binary payloads too, and the response says which of the two it is in an `encoding` field alongside `path`, `size` and `content`. The route is capped by `PELICAN_MAX_READ_BYTES` (10 MiB by default) because the contents travel in the response body; the cap is enforced while reading rather than after, so an oversized object is never pulled into the API's memory just to be rejected, and the caller is told to use `/download` instead. Failures are distinguishable from the status code: 404 when the object is not in the federation, 413 when it is past the limit, 502 when the federation cannot be reached.

### Backwards compatibility
- Purely additive. `PELICAN_MAX_READ_BYTES` is optional and defaults to 10 MiB, and a missing, non-numeric or non-positive value falls back to that default, so existing deployments need no change. The new route sits behind the same authorization as the rest of the Pelican routes, and is only mounted when `PELICAN_ENABLED` is set.

## [0.34.22] - 2026-08-30

### Fixed
- **The Pelican federation routes required no credentials at all.** Every route in `api/routes/pelican_routes.py` — `GET /pelican/federations`, `/browse`, `/info`, `/download` and `POST /pelican/import-metadata` — was mounted with no authentication and no authorization: the module never imported `Depends`, the router carried no `dependencies`, and the only middlewares on the application are correlation IDs and CORS, so nothing gated them anywhere along the path. Anyone able to reach the port could enumerate a namespace, stream files out of the configured federation, and attach resources to an existing package. The `PELICAN_ENABLED` flag hid the problem rather than solving it: it decides whether the router is mounted, so the routes were only closed on deployments that had Pelican switched off entirely. The router now carries a read-tier dependency covering every route it holds, and `/import-metadata`, which writes to the catalog, additionally takes the write-tier dependency used by the rest of the registration routes. The gate is declared on the router rather than repeated on each route so that a Pelican route added later inherits it instead of shipping open.

### Backwards compatibility
- Callers of `/pelican/*` must now send a bearer token, and the authenticated user needs a viewer, writer or admin role on the endpoint — writer or admin for `/import-metadata`. An anonymous request that used to succeed now returns 401, and an authenticated user without a role tier gets 403. No web UI code calls these routes, so the admin console is unaffected; scripts and notebooks that reached them without a token need updating. Deployments running with `PELICAN_ENABLED` unset are unaffected, since the routes were never mounted there.

## [0.34.21] - 2026-08-26

### Removed
- **Three generated files that were tracked despite being listed in `.gitignore`.** `.gitignore` only stops *untracked* files from being added, so a file committed before its rule existed stays tracked and keeps reappearing as modified. `.coverage` — the binary SQLite database written by `pytest --cov` — had been tracked since v1.0.0 and was rewritten on every local test run, so anyone running the suite got a spurious modification in `git status` and could commit it by accident with `git commit -a`. The two `docs/.ipynb_checkpoints/` files were Jupyter editor autosaves duplicating the tutorials beside them. All three are now untracked; none were used by the API, the tests, the installer or CI.

### Backwards compatibility
- No code changed. Existing clones keep their local copies of these files — they simply stop being tracked after pulling, so a local `pytest --cov` run no longer dirties the working tree.

## [0.34.20] - 2026-08-26

### Added
- **The web UI tests now run in CI.** `ui/` carries 37 test cases across three suites, covering OIDC enablement and callback handling, role resolution — including the `group:{uuid}:admin` bug that once locked endpoint administrators out of the management areas — and dataset metadata and spatial geometry parsing. None of them ran on a pull request: CI installed Python dependencies and ran `pytest`, and nothing installed npm dependencies. Frontend regressions could land unnoticed, which matters here because most recent changes are to the UI. A `ui-test` job now runs them on every pull request and on `main`, using Node 18 to match the build stage of `Dockerfile.allinone`.

### Removed
- **The Create React App scaffold test.** `ui/src/App.test.js` was the untouched CRA template asserting that the page renders a "learn react" link. `App.js` renders the admin console router and has never contained that text, so the test could only fail; it survived unnoticed precisely because the UI suite was never run. Removed rather than rewritten: the value in this suite is in the behavioural tests, and a smoke test that mounts the whole router would have to stub `window.__EP_CONFIG__`, which only exists at container runtime.

### Backwards compatibility
- CI only. No application code changed, and the shipped bundle is unaffected.

## [0.34.19] - 2026-08-26

### Changed
- **The GitHub release is now created after the Docker image is published, not before.** The previous release flow published the release first and built the image from that event, so anything failing in between left a published release whose image had never been pushed — `docker pull` served the old version while the release notes described the new one. This was not hypothetical: it happened twice while releasing 0.34.18, once on a credentials error and once on a GitHub Actions outage. The workflow now triggers on a `v*` tag being pushed, and creates the release as its final step, once the image is on Docker Hub. A failed run leaves no release at all, and re-running the workflow for the same version finishes the job without cutting a new tag. Release notes are taken from that version's `CHANGELOG.md` section, so the release page and the changelog cannot drift apart, and a tag whose SemVer version carries a prerelease identifier (`v0.35.0-rc1`) is published as a prerelease without moving `latest`.

### Backwards compatibility
- No runtime change; the API and the image contents are untouched. The manual step changes: releases are no longer created with `gh release create`. Push the `vX.Y.Z` tag and the workflow creates the release. Publishing a release by hand no longer builds anything.

## [0.34.18] - 2026-08-26

### Added
- **The Docker Hub image is published automatically when a GitHub release is published.** `rbardaji/ndp-ep-api` was pushed by hand and the build and push commands were not written down anywhere in the repository, so a release could be tagged while Docker Hub still served the previous image — `docker pull rbardaji/ndp-ep-api:latest` then handed users code that did not match the release notes. A new "Publish Docker image" workflow builds `Dockerfile.allinone` on the `release: published` event and pushes it as both the version tag and `latest`. A prerelease pushes only its own version tag, so `latest` is never moved to an unreleased build. The workflow can also be started by hand (`workflow_dispatch`) with an explicit version, to republish an image without cutting a new release.
- **A release whose tag disagrees with `swagger_version` fails before the image is built.** `swagger_version` is reported at `/status/`, in `/docs` and in the periodic metrics payload, so a tag that does not match it silently misreports every deployment built from that release. `scripts/check_release_version.py` compares the two and stops the workflow on a mismatch, naming both versions.

### Backwards compatibility
- No runtime change: the API, the image contents, and the published image name and tags are all unchanged. The image is built for `linux/amd64`, the only platform that has ever been published. Publishing now depends on the `DOCKERHUB_USERNAME` and `DOCKERHUB_TOKEN` repository secrets; without them the workflow fails at the login step, leaving the GitHub release itself unaffected.

## [0.34.17] - 2026-08-17

### Added
- **Service search results show how to reach the service through the proxy.** A service card now shows the Endpoint proxy URL (`/services/redirect/<name>`) — the address a caller actually uses — instead of only the service's own URL and metadata. For an open service the URL can be opened directly in a browser (there is an "Open" link); for a service that requires authentication the card explains that the proxy only accepts a bearer token in the `Authorization` header, so the URL cannot be opened in a plain browser tab and must be called with a token (curl, the ndp-ep client, etc.).

### Backwards compatibility
- UI only. The proxy endpoint and its behaviour are unchanged; the card just surfaces the address and how to use it.

## [0.34.16] - 2026-08-17

### Added
- **A "Require authentication" checkbox when registering a service.** A service can require its callers to be authenticated, but the only way to turn that on from the UI was to add an `Additional metadata` pair with the exact key `requires_auth` — undiscoverable unless you knew the internals. The service form now has a labelled checkbox that sets the same underlying extra, so protecting a service no longer depends on knowing a magic key. The free-form metadata section stays for everything else.

### Fixed
- **Registering a service now confirms and returns to Search.** The submit button sits at the bottom of a long form, and the success message was shown above it — off-screen — so a successful registration read as "nothing happened". Registering now takes you to Search with a success banner, where the new service is listed.

### Backwards compatibility
- UI only. The stored value is unchanged (`requires_auth`), so services protected by hand and services protected through the checkbox are identical, and existing services are unaffected.

## [0.34.15] - 2026-08-17

### Changed
- **S3 bucket/object storage moved from the top bar into the "+ New" menu as "S3 storage".** It was a top-bar entry ("S3 Management") separate from everything else you create; it now sits in "+ New" alongside the other creatable resources, the same way organizations and datasets do, and the top bar is left to browsing. It still opens the same bucket-and-object page and is shown whenever S3 is enabled (raw storage needs no catalog).

### Fixed
- **"S3 resource" in the "+ New" menu now requires a local catalog, not just S3.** Creating an S3 resource registers a package in the local catalog (a dataset whose resource points at an S3 URL), so it needs a catalog to succeed; the registration route is not even mounted without one. The previous release gated the entry on `s3_enabled` alone, so an Endpoint with S3 but no local catalog offered it and using it failed with a 404. The entry is now shown only when S3 is enabled **and** a local catalog exists. The "+ New" menu appears whenever anything in it can be created — including "S3 storage" on an S3-only Endpoint with no catalog.

### Backwards compatibility
- UI only. An Endpoint with both a local catalog and S3 offers the same actions as before, only with S3 storage reached through "+ New" instead of the top bar.

## [0.34.14] - 2026-08-17

### Fixed
- **The "+ New" menu only offers what the Endpoint can actually create.** It listed every resource kind a writer could create — organization, dataset, service, Kafka topic, URL resource, S3 resource — regardless of whether the underlying piece was configured, so an Endpoint without Kafka still offered "Kafka topic", one without S3 still offered "S3 resource", and one with no local catalog still offered datasets. Each entry now appears only when what it needs is present: the catalog entries (organization, dataset, service, URL resource) when the Endpoint has a local catalog, "Kafka topic" when streaming is enabled, and "S3 resource" when S3 is enabled. When none apply, the "+ New" menu is not shown. It reads the flags the status endpoint already reports, mirroring how the S3 Management entry is gated.

### Backwards compatibility
- UI only. An Endpoint that has a local catalog, Kafka and S3 shows exactly the same menu as before.

## [0.34.13] - 2026-08-17

### Added
- **The installer can configure S3 object storage.** Previously the installer always wrote S3 as disabled and nothing re-enabled it, so object storage could only be added by editing the `.env` and starting the container by hand. It now offers S3 like the other optional pieces — a `--s3` flag and an interactive prompt — in two modes: install the bundled MinIO alongside the Endpoint (compose profile `s3`), or point at an S3-compatible service you already run (including Amazon S3) with `--s3-endpoint`/`--s3-access-key`/`--s3-secret-key`/`--s3-region`/`--s3-secure`. When S3 is not chosen, nothing changes from before.

### Backwards compatibility
- Additive. An install that does not ask for S3 renders exactly as it did; the bundled MinIO is only started when S3 is chosen without an external endpoint.

## [0.34.12] - 2026-08-17

### Fixed
- **The UI no longer shows S3 Management when S3 is disabled.** The "S3 Management" navigation entry was shown to any user who could write, regardless of whether S3 storage was enabled on the Endpoint, and the page loaded and only failed once it called the backend. S3 is off by default and stays off unless explicitly provisioned, so most Endpoints offered a feature that could not work. The entry is now hidden when S3 is not enabled — mirroring the other optional integrations, which are simply absent when not configured — and opening the page directly redirects to the landing page instead of showing a page that can only fail. The gate reads the `s3_enabled` flag the status endpoint already reports.

## [0.34.11] - 2026-08-12

### Added
- **`POST /token` compatibility alias for login.** Existing clients — notably already-installed versions of the `ndp-ep` Python library — authenticate by posting **form-encoded** `username` and `password` to `/token`, but the API exposed login only at `POST /user/login` with a JSON body, so those requests got a 404 and the client could not log in until it upgraded. The API now also answers `POST /token` with form-encoded credentials, returning the same authentication result as `/user/login`. New integrations should keep using `/user/login`.

### Backwards compatibility
- Additive. `/user/login` is unchanged; `/token` is a new route that accepts the form these clients already send.

## [0.34.10] - 2026-08-12

### Fixed
- **Endpoint editors can write.** The write-operation gate recognized the write tier only through `ndp_writer` / `group:{ep}:writer`, but the identity provider and the platform name that tier **editor** — the roles it issues are `group:ndp_ep/ep-{id}:editor` and the per-endpoint permission levels are admins/editors/viewers. So an editor of an endpoint was denied create, update and delete even though the role is meant to grant exactly that (administrators were unaffected). The writer tier now accepts the editor role names (`ndp_editor`, `group:{ep}:editor`) alongside the writer ones.

### Backwards compatibility
- Additive. Existing `ndp_writer` / `group:{ep}:writer` recognition is unchanged; editors are now also recognized.

## [0.34.9] - 2026-08-09

### Added
- **A service can require its callers to be authenticated.** The proxy at `/services/redirect/{name}` carries no authentication of its own: whoever reaches the Endpoint reaches the service through it. A service that should not be open now says so with a `requires_auth` extra, and the Endpoint validates the caller's bearer token before forwarding anything — an anonymous caller gets `401` with a `WWW-Authenticate` challenge and the service is never contacted. Subpaths are covered too, so `/services/redirect/{name}/anything` is not a way around it. `True`, `true`, `1`, `yes` and `on` all mean protected.
- A decision flowchart, **Who gets through**, alongside the sequence diagram: what registering decides once, and the order of questions every call is then answered by — service found, protection asked for, token presented, token accepted, service reachable — with the status each dead end produces.
- The service sequence diagram documents it, including what it does *not* do: the check is authentication, not authorization — it does not look at groups or roles — and the `Authorization` header still reaches the service, so whoever registers one receives the tokens of everyone who uses it.

### Backwards compatibility
- **A service without that extra is exactly as open as before**, which is every service registered until now. The behaviour changes only for services that ask for it.
- `get_service_url` keeps its signature and its callers; the access rule comes from a new `get_service_access`, which it delegates to, so both are answered by a single catalog search.

## [0.34.8] - 2026-08-09

### Fixed
- **A registered Endpoint can publish to the staging catalog without being adjusted by hand.** The registration returns a staging URL and token and the installer wrote both, but left `PRE_CKAN_ORGANIZATION` empty — so a promoted dataset kept its local organization (`services`, or whatever the local catalog calls it), which the staging credentials cannot write to. Every publish failed with `Access denied: User <user> not authorized to add dataset to this organization`, an error naming a user rather than the missing setting. The installer now derives it from the configuration id — `ep-<config-id>`, the organization the Federation minted the token for — and asks the staging catalog to confirm it accepts writes there before anything is written, naming the organizations it would accept when it does not.

### Added
- **Sequence diagram of a service's life** ([docs/sequence-diagrams/registering-and-using-a-service.md](docs/sequence-diagrams/registering-and-using-a-service.md)): registered in the catalog, reached through the Endpoint, and promoted for review. It states the three things that catch people out — `owner_org` must be `services`; the redirect is a proxy rather than a 302, takes no token, and calls the service from inside the Endpoint's container, so an address that works from the operator's shell may not resolve there; and publishing needs an organization the staging catalog accepts.

### Backwards compatibility
- An Endpoint installed before this keeps its empty `PRE_CKAN_ORGANIZATION` until it is re-installed or the value is set by hand.

## [0.34.7] - 2026-08-09

### Added
- **Access requests can be enabled at install time, and what they need gets installed.** `ENABLE_ACCESS_REQUESTS` turns on the workflow where a user asks for access to an Endpoint and an administrator approves or rejects it, but the installer never mentioned it, so every installation inherited the `False` from `example.env`. The requests are stored in MongoDB, read through `MONGODB_CONNECTION_STRING` regardless of the catalog backend — so on CKAN or with no catalog at all, the setting pointed at a MongoDB that nothing had stood up. The installer now asks, and answering yes uses the catalog's MongoDB where there is one and installs a MongoDB for it where there is not. `--access-requests` covers the unattended case.

### Changed
- **Starting a MongoDB no longer publishes a database administration console.** `mongo-express` shared the `mongodb` compose profile, so choosing MongoDB as the catalog — and, with the change above, enabling access requests on an Endpoint that has none — brought up a console on port 8082 exposing the whole database, with the demo credentials that are identical in every deployment. It now has a profile of its own and is started only when asked for: `docker compose --profile mongodb --profile mongo-express up -d`. The `full` profile still includes it.

### Backwards compatibility
- Access requests stay off unless asked for, at the prompt or with the flag, so an existing installation re-run without it is configured exactly as before.
- Enabling them on a CKAN or no-catalog Endpoint adds the `mongodb` compose profile, which starts a MongoDB container alongside the Endpoint.
- A deployment that relied on `mongo-express` coming up with the `mongodb` profile has to add `--profile mongo-express`. A container already running is unaffected until the stack is brought down.

## [0.34.6] - 2026-08-09

### Added
- **Sequence diagram of publishing a dataset** ([docs/sequence-diagrams/publishing-a-dataset.md](docs/sequence-diagrams/publishing-a-dataset.md)). Where a dataset actually goes — registered in the local catalog, promoted from there to the staging catalog for review — and why the global catalog is never a publishing target. Every gate is marked with the status code it produces: the routes that are absent rather than answering an error when there is no local catalog, the 400 when the staging catalog is off, and the 403 from group access and roles. It also maps each install the installer can produce onto what it can and cannot publish, and explains why the staging credentials are not something to fill in by hand. The existing documentation described the three catalogs as boxes, which did not answer whether a given Endpoint can publish at all.

### Backwards compatibility
- Documentation only. No API behavior, request/response shapes, or routes change.

## [0.34.5] - 2026-08-04

### Added
- **Sequence diagram of a registered install** ([docs/sequence-diagrams/installing-registered-no-catalog.md](docs/sequence-diagrams/installing-registered-no-catalog.md)). The companion to the standalone one: the same lightest install, but registered with the Federation. It follows the run from the first prompt to the Endpoint reporting metrics, and opens up what the registration itself does on the operator's behalf — a Keycloak client, a group with them as its administrator, a staging-catalog token and an entry in Affinities, across three services none of which a standalone install touches. It says which of those the Endpoint actually uses, lists the `.env` values that differ from a standalone install and where each comes from, and notes that a token minted before the group existed does not carry it.

### Backwards compatibility
- Documentation only. No API behavior, request/response shapes, or routes change.

## [0.34.4] - 2026-08-04

### Added
- **Install guide for the one-line script** ([docs/installing-with-the-script.md](docs/installing-with-the-script.md)). Walks through `bash <(curl -fsSL https://bit.ly/ndp-ep)` — what to have ready, registering with the Federation, and each catalog option (no catalog, MongoDB installed or existing, CKAN installed or existing) with the optional features, each with a place for a short screen recording. Linked from the README Quick Start.

### Backwards compatibility
- Documentation only. No API behavior, request/response shapes, or routes change.

## [0.34.3] - 2026-08-04

### Changed
- **The installer no longer offers identity-provider sign-in.** It asked whether to offer it and then asked for a client id, but there is no client an Endpoint can use: the ones a Federation registration creates are confidential, so the browser's code exchange is refused with "Invalid client or Invalid client credentials", and their tokens carry no `sub` claim — which `AUTH_API_URL` looks the user up by, so validation answers 500 even once the exchange succeeds. The scope that supplies `sub` cannot be requested from the Endpoint. Answering yes could only produce a login button that fails after a successful sign-in, which reads as a credentials problem and is not one. The question is gone until how this is meant to work is settled with whoever administers the identity provider.

### Backwards compatibility
- The `OIDC_*` settings are unchanged, still documented in `example.env` and `docs/configuration.md`, and still read by the API and the UI. A deployment with a working client switches sign-in on by editing `.env`; the installer simply never turns it on.
- An Endpoint already running with sign-in enabled is unaffected until it is re-installed. Re-running the installer renders a fresh `.env` with `OIDC_ENABLED=False`, as it did before this change whenever the question was answered no, so those three values have to be put back by hand — the previous file is kept as `.env.backup.<timestamp>`.

## [0.34.2] - 2026-08-04

### Fixed
- **Re-running the installer no longer keeps the previously built image.** The stack was started with `docker compose up -d`, which builds only when no image exists, so on any machine that had run an Endpoint before, the container came back from the image built the first time and the current checkout was never compiled in. The install reported success while running old code — a route added since answered 404, and the UI served was the one built then — while `.env`, regenerated on every run, was current, which made the mismatch read as a configuration problem rather than a stale build. It is now started with `--build`, as the CKAN stack already was. Unchanged sources come from the layer cache.

### Backwards compatibility
- Installs take longer when sources changed since the last run, because the image is rebuilt rather than silently reused. Nothing else changes.

## [0.34.1] - 2026-08-03

### Fixed
- **An Endpoint installed without a Federation registration no longer reports to it.** The installer wrote `IS_PUBLIC` only when a registration was fetched, so declining to register left the `True` that `example.env` carries as a demo default, with `METRICS_ENDPOINT` still pointing at the Federation. A deliberately standalone Endpoint posted its public IP, organization, endpoint name, system usage and catalog counts to a platform it had not joined — and the Federation accepted them. `IS_PUBLIC` is now switched off with the rest of the defaults and turned back on only by a registration that asks to be listed. Metrics are still collected and logged locally; nothing leaves the Endpoint.

### Backwards compatibility
- Only new installations are affected. An existing `.env` keeps whatever `IS_PUBLIC` it has; set it to `False` by hand on an Endpoint that should not be reporting.
- Installing with `--config-id`, or answering yes to the registration prompt, is unchanged: the registration decides, as before.

## [0.34.0] - 2026-08-03

### Added
- **An Endpoint can be installed with no local catalog.** `LOCAL_CATALOG_BACKEND=none` is a deployment that stores nothing locally — no MongoDB, no CKAN, nothing to install. It authenticates users, searches the platform's global catalog, serves its UI and reports to the Federation, which is what most Endpoints are asked to do. The installer offers it as the first answer to the local-catalog question and renders it together with `CKAN_LOCAL_ENABLED=False`, blanking the CKAN and MongoDB settings so nothing points at a service that was not installed. A catalog can be added later by running the installer again with `--backend mongodb` or `--backend ckan`.
- `catalog_settings.has_local_catalog`, so callers can skip local catalog work instead of asking for a repository that does not exist.

### Changed
- **The installer's default backend is now `none`.** The lightest install is the one that needs no decisions; asking for MongoDB or CKAN is opting in to more. Runs that relied on the previous default of `mongodb` must now pass `--backend mongodb` explicitly.
- **The readiness probe no longer checks a local catalog nothing can reach.** `/ready` reported the catalog as `disabled` only for the CKAN backend; with any other backend it probed the catalog even when `CKAN_LOCAL_ENABLED=False` had already unmounted the local catalog routes and made `/search?server=local` answer 400. An Endpoint deliberately configured without a usable local catalog was reported unhealthy with HTTP 503. It is now reported `disabled` whenever the local catalog cannot be reached through the API, on any backend.
- `/status` reports the backend as disconnected without attempting a connection when there is no local catalog, instead of logging a failed one every call.

### Fixed
- **A container built today starts again.** `requirements.txt` constrained nothing, so a fresh install resolved `mcp` 2.0.0, whose low-level `Server` no longer accepts the positional arguments `fastapi-mcp` 0.4.0 passes it. `FastApiMCP(app)` runs at import time, so the API did not come up at all and CI failed on every branch; images built earlier were unaffected because their dependencies were resolved when they were built. Pinned to `mcp<2.0.0` until `fastapi-mcp` supports it.
- **An Endpoint with no local catalog keeps reporting to the Federation.** Catalog statistics are collected inside the same `try` as the rest of the metrics payload, so asking for a repository that does not exist left the payload empty and skipped the POST entirely — the Endpoint would have gone silent rather than reporting without dataset counts. With no catalog the counts are reported as zero and the metrics go out as usual.

### Backwards compatibility
- Existing deployments are unaffected: `ckan` and `mongodb` behave exactly as before, and the new behaviour applies only to `LOCAL_CATALOG_BACKEND=none`.
- The one behaviour change for existing setups is the readiness probe: a deployment running with `CKAN_LOCAL_ENABLED=False` and a MongoDB backend was answering 503 and now answers 200 with the catalog reported `disabled`.
- Unattended installer runs that did not pass `--backend` used to get MongoDB and now get no catalog. Add `--backend mongodb` to keep the previous result.

## [0.33.5] - 2026-07-27

### Fixed
- **Authentication-service failures are no longer reported as invalid tokens.** `get_current_user` raised `HTTPException(502)` for an unreachable or misbehaving auth service inside a `try` whose trailing `except Exception` rewrote everything as `401 "Authentication failed"` — so an auth service that was down, returning 500, or answering an unexpected status looked exactly like a mistyped token. Deliberately-raised statuses now propagate unchanged (`except HTTPException: raise`), an unreachable service and unexpected errors return `502`, and only a token the service actually rejects returns `401`.

### Backwards compatibility
- A genuinely invalid token still returns `401`. Cases that were previously mislabelled `401` (auth service down, 500, unexpected status) now correctly return `502`.

## [0.33.4] - 2026-07-27

### Added
- **Deployment metadata in the metrics report.** The periodic metrics the Endpoint sends to the Federation now include its NetBird connectivity (enablement, address, group — from `NETBIRD_ENABLED`/`NETBIRD_IP`/`NETBIRD_GROUP`), the CKAN URL it publishes to, and a boolean saying whether a CKAN API key is configured. This lets the platform see an Endpoint's connectivity and catalog wiring at a glance. No secret or secret-derived value is ever sent — only the "configured" boolean. Based on a change from @salharir, with the CKAN API key and its fingerprint dropped from the payload (a metrics endpoint is not a place for secrets).

### Backwards compatibility
- Additive only. The extra fields appear in the metrics payload; no routes or request/response shapes change.

## [0.33.3] - 2026-07-27

### Added
- **An installer that ships with the code it installs** (`install/`). Driven by a Federation registration: `./install/install.sh --config-id <id>`. It renders `.env` from `example.env` rather than keeping its own list of settings, selects optional services through compose profiles, and verifies the authentication service and CKAN before writing anything.
- `--backend ckan` installs CKAN, waits for it, creates a sysadmin and mints an API token, storing it in `.env.install-state` so re-running reuses it instead of minting another. Point at an existing CKAN with `--ckan-url` and `--ckan-api-key` instead.
- `install/tests/sandbox.sh` runs the installer inside a throwaway Docker-in-Docker container, so each run starts from a clean machine and the host's Docker state is untouched.
- A test that fails when the installer sets a variable `example.env` does not document. It caught `IS_PUBLIC`, which the API reads and `docs/configuration.md` documents but `example.env` omitted, so no generated deployment had ever set it.

### Changed
- `docker-compose.yml` publishes the API on `${EP_API_PORT:-8002}`. The port was previously a literal that the old installer rewrote with `sed`; the pattern had stopped matching, and `sed -i` exits 0 when it matches nothing, so the override silently did nothing.

### Fixed
- **Endpoint administrators are recognized when their role uses the Keycloak group path.** Per-endpoint role recognition was keyed on `AFFINITIES_EP_UUID` (`group:{uuid}:admin`), but the identity provider emits the full group path (e.g. `group:ndp_ep/ep-{id}:admin`). On endpoints registered through the Federation or created by the installer, `AFFINITIES_EP_UUID` is unset, so every endpoint-scoped admin/writer/viewer role was missed — the API reported an effective role of `none` and the UI hid the management areas. Roles are now derived from the configured `GROUP_NAMES` (which hold the group paths the provider issues) and compared with path normalization, while the `AFFINITIES_EP_UUID` forms keep working for older deployments. Based on a fix from @Yutian-Qin and @salharir.

### Removed
- The two stale installers at the repository root (`install.sh`, `setup.sh`). Neither had been updated since January, both had fallen behind `example.env` by eleven variables, and `setup.sh` had diverged from its counterpart in `sci-ndp/NDP-EP` by more than 1700 lines.

### Backwards compatibility
- No routes or request/response shapes change. Existing `ndp_admin` and `group:{AFFINITIES_EP_UUID}:*` role recognition is preserved.

## [0.33.2] - 2026-07-25

### Fixed
- **Endpoint administrators can now reach the UI management areas.** The admin dashboard and the access-request review page were shown only to holders of the platform-wide `ndp_admin` role. A user who administers *this* endpoint holds `group:{endpoint-uuid}:admin`, which the UI's client-side check missed — it matched only `ndp_admin` or names ending in `_admin`, and the canonical role ends in `:admin`. The UI now trusts the backend's `effective_role` (which already resolves every admin role form) to decide admin status, so endpoint administrators see the areas their role grants. The admin helper moved to `ui/src/services/roles.js` and is unit-tested.

### Backwards compatibility
- UI only. No API behavior, routes, or request/response shapes change. The backend already reported `effective_role`; the fallback that matches role strings is kept for older backends and now also recognizes the `:admin` form.

## [0.33.1] - 2026-07-25

### Fixed
- **The test token is no longer rejected on endpoints with group-based access enabled.** The user information fabricated for the test token carried the role `admin`, which the endpoint does not recognize (`ndp_admin` is the platform admin role), and no groups. With `ENABLE_GROUP_BASED_ACCESS=True` this failed the entry check, so `/user/info` returned 403 and the UI refused to let the test token in — and even where admitted it resolved to no effective role. The test token now carries `ndp_admin`, so it grants the full access it is meant to, regardless of group-based access.

### Backwards compatibility
- Only the roles reported for the test token change. No routes or request/response shapes change. The test token remains a development convenience that should be left unset in production.

## [0.33.0] - 2026-07-20

### Added
- **Sign in through the identity provider.** The UI login screen can now send the user to the identity provider's own login page, where the federated providers configured on the realm (CILogon, EarthScope, ORCID) are offered. This matters because users arriving with institutional credentials have no password in the realm, so the username/password form never worked for them — their only way in was to sign in on nationaldataplatform.org, find their access token and paste it by hand.
- Off by default behind `OIDC_ENABLED`, and configured with `OIDC_ISSUER` and `OIDC_CLIENT_ID`. The Authorization Code flow with PKCE is used against a **public** client, so no client secret has to be shipped with the Endpoint. `OIDC_SCOPE` is optional and defaults to `openid profile email`.
- Nothing about a particular identity provider is baked into the build: the endpoints are read from the realm's OpenID discovery document, and the button wording comes from `OIDC_BUTTON_LABEL` / `OIDC_HELP_TEXT`, whose defaults are provider-neutral. Moving from a local Keycloak to production is a change of `OIDC_ISSUER`.
- The callback is handled at `<ROOT_PATH>/ui/auth/callback`, which must be registered as a valid redirect URI on the client. The client must also issue the `sub` claim — `AUTH_API_URL` looks the user up by it. `OIDC_ISSUER` and `AUTH_API_URL` must point at the same identity provider. See `example.env` and [docs/configuration.md](docs/configuration.md) for the full requirements.

### Changed
- When the identity provider authenticates the user but the Endpoint cannot validate the resulting token, the UI now says so explicitly instead of reporting "Invalid token", which read as mistyped credentials even though the sign-in had succeeded.

### Backwards compatibility
- The access token and username/password sign-in methods are unchanged and remain available.
- `OIDC_ENABLED` defaults to `False`, so existing deployments behave exactly as before until they opt in. A deployment that switches it on without both `OIDC_ISSUER` and `OIDC_CLIENT_ID` shows no button rather than one that fails on click.
- PKCE needs `crypto.subtle`, which browsers expose only in secure contexts. On a plain-http or bare-IP deployment the button is shown disabled with an explanation rather than silently downgrading to the weaker `plain` challenge method; the other two sign-in methods still work there.

## [0.32.4] - 2026-06-05

### Added
- **README: "Local / IP-based deployment (no domain, no TLS)" section.** Consolidates the rules for evaluating the Endpoint on a bare IP/`localhost` without a domain or certificate: use `http://` not `https://`, use the host's real IP (not internal overlay/pod addresses), the correct ports, profiles without Pelican, rebuilding after updates, and the Kafka/streaming reachability caveat (the Endpoint returns the configured `KAFKA_HOST`/`KAFKA_PORT` verbatim, so clients outside the Docker network need externally reachable values, not internal names like `kafka:9093`).

### Changed
- **Python client and demo-slide examples clarify `http` vs `https`.** The `https://…` `base_url` examples in the automation guide and the demo presentation now note that `https` assumes a real domain with a TLS certificate, and that a bare IP/`localhost` deployment should use `http://`.

### Backwards compatibility
- Documentation only. No API behavior, request/response shapes, or routes change.

## [0.32.3] - 2026-06-05

### Fixed
- **The "Verify Installation" steps no longer point to an endpoint that returns `401`.** `/status/` requires an authentication token and returns `401` without one, so following the verification list produced a misleading failure on a fresh install. The quick verification now lists only the unauthenticated URLs that return success (`/docs`, `/ui/`, `/health`), with a note that `/status/` exists but requires a token.

### Backwards compatibility
- Documentation only. No API behavior, request/response shapes, or routes change.

## [0.32.2] - 2026-06-05

### Fixed
- **The README `docker run` command no longer leaves the API unreachable.** It mapped the host port to container port `8000`, but the published `rbardaji/ndp-ep-api` all-in-one image serves the app through nginx on container port **80**, so nothing answered and every verification URL failed even though the container was healthy. The command now maps to `:80`, with a note explaining the all-in-one image and its port.

### Changed
- **The "Verify Installation" section is clearer and more complete.** It now lists the Web UI (`/ui/`) and the liveness endpoint (`/health`) alongside the docs and status URLs, and notes that the `docker compose` default host port is `8002` (vs `8001` for the `docker run` example).

### Backwards compatibility
- Documentation only. No API behavior, request/response shapes, or routes change.

## [0.32.1] - 2026-06-04

### Fixed
- **The container health check no longer reports `unhealthy` when `ROOT_PATH` is set.** The check was hardcoded to `http://localhost/health` (through nginx), but when `ROOT_PATH` is configured nginx serves the API under `${ROOT_PATH}/`, so that path returned `404` and the container stayed permanently `unhealthy` even though the API was working. Both the `docker-compose.yml` and `Dockerfile.allinone` health checks now probe uvicorn directly at `http://localhost:8000/health`, which is independent of nginx and of `ROOT_PATH`.
- **`example.env` no longer ships a broken `METRICS_ENDPOINT` value.** The placeholder text `NDP_FEDERATION_METRICS_ENDPOINT default to federation/test` is replaced with the real default collector URL, so copying `example.env` verbatim yields a working configuration.

### Changed
- **Quick Start documentation steers new deployments away from `--profile full`.** The README now recommends starting only the profiles you need and documents that the `full`/`pelican` profiles start the Pelican federation services, which require additional TLS/federation setup and will restart-loop on a fresh local machine. This prevents a working installation from looking broken.
- **`example.env` clarifies the CKAN fields when using the MongoDB backend.** `CKAN_URL`/`CKAN_API_KEY` should stay empty with `LOCAL_CATALOG_BACKEND=mongodb`, and the note explains that `CKAN_LOCAL_ENABLED` is the master switch for local catalog writes for any backend, not a "use CKAN" flag.
- **README documents how to update to a new version.** Added a note that `docker compose up` reuses a previously built image and must be rebuilt (`build --no-cache` / `up -d --build`) after pulling new code, plus how to confirm the running version (and how to spot a stale pre-nginx image from the `docker ps` `COMMAND` column).

### Backwards compatibility
- Documentation and example-configuration only. No API behavior, request/response shapes, or routes change.

## [0.32.0] - 2026-05-31

### Added
- **Search results now show a dataset's spatial extent on a map.** When a result card is expanded, the `spatial` GeoJSON geometry is drawn on an OpenStreetMap basemap (via Leaflet) and the view is fitted to its bounding box, so the geographic area a dataset covers is visible at a glance instead of being shown as a raw coordinate string.

### Changed
- **The expanded metadata section of a search result is easier to read.** CKAN `extras` fields now use human-friendly labels (e.g. `data_vintage` → "Data vintage"), harvest provenance (`harvest_*`) is grouped into its own subsection, and long opaque values such as UUIDs are shown in a monospace font. All fields previously shown are still surfaced; when a `spatial` value is not parseable geometry it falls back to plain text.

### Backwards compatibility
- UI-only change. No API behavior, request/response shapes, or routes change.

## [0.31.0] - 2026-05-26

### Changed
- **S3 Management is now restricted to users with write permission.** The S3 Management navigation entry is only shown to writers and admins (it was previously visible to everyone), and the underlying bucket/object endpoints (`/s3/buckets`, `/s3/objects`) now require the writer role via `get_user_for_write_operation`. Previously any authenticated user — including viewers and users with no role — could list, create and delete buckets and objects. This brings the administrative S3 storage tool in line with the viewer/writer/admin model already used across the Endpoint.

### Security
- Read-only users can no longer reach the S3 Management endpoints. Requests without write permission receive `403 Forbidden`.

### Backwards compatibility
- API request/response shapes and route paths are unchanged. The only change is the required permission level on the `/s3/buckets` and `/s3/objects` endpoints: callers that previously relied on viewer-level (or no-role) access to these endpoints will now receive `403` and must hold the writer role. Writers and admins are unaffected.

## [0.30.0] - 2026-05-20

### Changed
- The "+ New" menu now also creates **Kafka topic**, **URL resource** and **S3 resource** (next to Organization, Dataset, Service). Their pages (`/kafka-topics`, `/url-resources`, `/s3-resources`) are simplified to single-purpose creation forms — listing, editing and deletion are dropped, mirroring the earlier organization/service/dataset reorganization. Listing and deletion of these resources now happen on the Search page (they are CKAN packages, appear in the Datasets group, and owned ones expose the existing Delete action).
- The "Resources" navigation dropdown is removed. Its only remaining entry that is not a catalog-creation flow — **S3 Management** (bucket/object management) — is now a top-level navigation item.

### Backwards compatibility
- UI-only reorganization. No API behavior, request/response shapes, or routes change. The `/kafka-topics`, `/url-resources`, `/s3-resources` routes remain (now create-only) and `/s3-management` is unchanged.
- Resources registered before the creator-hash feature do not expose a Delete action on Search; no migration is performed.

## [0.29.0] - 2026-05-19

### Added
- `docs/roles-and-permissions.md`: operator/support reference for the role model. Covers the three tiers and what each can do, the `ndp_{tier}` and `group:{AFFINITIES_EP_UUID}:{tier}` naming convention (and the legacy `{uuid}_admin` form), how `effective_role` is derived and where that code lives, how realm roles reach the JWT through the client's protocol mapper (with the empirically-verified note that newly created realm roles need no per-role client change), the AAI API surface for role/group management with exact request shapes, the "editor (AAI) vs writer (EP)" gotcha, and step-by-step guidance for the two "I need more roles" scenarios (reuse an existing tier in another group = config only, vs. a new permission level = Endpoint code change) plus when to escalate to NDP support.
- The same role reference is now reachable three ways:
  - **UI**: a new `/roles-help` page renders the guide in-app. The Access Requests page gained an **"Add more roles"** button next to Refresh that opens it, and the page links out to the full markdown reference on GitHub.
  - **Swagger**: the `POST /user/access-requests/{id}/approve` endpoint description now explains all three tiers (plus the deprecated `member` alias), the role naming convention, and points to `docs/roles-and-permissions.md`.
  - **README**: a "Role tiers" subsection under Group-Based Access Control links the doc and mentions the in-UI button.

### Backwards compatibility
- Additive only: one new UI route, one new button, an expanded Swagger description, a README link. No API behavior, request/response shapes or existing routes change.

## [0.28.0] - 2026-05-18

### Added
- Three explicit role tiers — Viewer (read-only), Writer (modify catalog content) and Admin (everything) — recognised in two flavours each, mirroring how the admin role already worked:
  - **Admin**: `ndp_admin` (global, already supported), plus per-endpoint `group:{AFFINITIES_EP_UUID}:admin` (the form Keycloak actually emits). The legacy form `{AFFINITIES_EP_UUID}_admin` is also still accepted for compatibility — we added matchers, we did not replace them.
  - **Writer**: `ndp_writer` (global) and `group:{AFFINITIES_EP_UUID}:writer` (per-EP). New.
  - **Viewer**: `ndp_viewer` (global) and `group:{AFFINITIES_EP_UUID}:viewer` (per-EP). New.
  - Implicit ordering: admin can do everything a writer can; writer can do everything a viewer can. A user only needs the highest tier they want — three separate role assignments are not required.
- New auth helpers exported from `api.services.auth_services`: `is_writer`, `is_viewer`, `effective_role`, `endpoint_group_role_name`, `get_user_for_read_operation`. The existing `is_admin` and `get_user_for_write_operation` are updated; the existing `get_user_for_endpoint_access` is unchanged.
- `GET /user/info` carries a new `effective_role` field (`admin`, `writer`, `viewer` or `none`). The UI uses it to decide which actions to expose without re-implementing the role-tier logic in the browser.
- UI gates write actions on the user's effective role:
  - The "+ New" menu in the navigation bar is hidden for viewers and users without a role.
  - The Delete action on owned organization, dataset and service cards in Search is hidden for viewers and users without a role.
  - The Publish action on owned dataset cards is hidden for viewers and users without a role.
  - Read paths (browsing Search results, expanding details) are unchanged.

### Changed
- `get_user_for_write_operation` now adds a role gate on top of the existing group-based-access gate. After group membership has been verified, the user must also carry at least the writer tier; otherwise the request is rejected with `403` and a friendly message asking an administrator to grant them the writer or admin role.
- The "Access Requests" approval flow now exposes three radios (Viewer / Writer / Admin) instead of the previous two (Member / Admin). The `POST /user/access-requests/{id}/approve` request body's `grant_type` accepts `viewer`, `writer` and `admin`; the legacy `member` value keeps working as an alias for `viewer` so existing API clients are unaffected. Approving as `writer` or `admin` adds the user to the EP group and then assigns the per-EP role on top via the AAI; approving as `viewer` only adds the user to the group (the AAI defaults the per-group role to viewer on join).
- `aai_client.assign_role` now takes a `group_name` argument and a bare tier name (`"admin"` / `"writer"`) — the AAI expects the per-group role to be specified as `(group_name, tier)` and builds the full `group:{group_name}:{tier}` name server-side. The previous signature was passing the already-prefixed string and got `"Missing token or group"` back from the AAI; tests had been mocking around it so the bug only surfaced once the UI actually exercised the approve-as-admin path on real data.

### Backwards compatibility
- **Strict default**: users that today belong to the EP group but have no role assigned were implicitly writers before this release; they now become "none" and lose write access until an administrator assigns them a role. The flow that adds approved users to the EP group via the AAI already assigns the `viewer` role automatically, so newly approved users land as viewers and have to be upgraded explicitly to writers.
- The legacy `{AFFINITIES_EP_UUID}_admin` role keeps working — we did not remove the old matcher.
- No request/response payload shapes change. The only addition on `/user/info` is `effective_role`, which clients that ignore unknown keys can safely ignore.
- The new realm roles (`ndp_writer`, `ndp_viewer`, the per-EP `group:{uuid}:writer` and `group:{uuid}:viewer` forms) have to be created in Keycloak before they can be assigned. The EP does not expose role creation; that step happens in the realm's admin console.

## [0.27.4] - 2026-05-14

### Added
- Dashboard: the group whose identifier matches the deployment's `AFFINITIES_EP_UUID` env value is now rendered in bold in the user's Groups list, so the user can tell at a glance which of their Keycloak groups ties them to this Endpoint. A hover tooltip explains the highlight. Matching covers all the shapes the auth service returns (plain string, or object with id/name/path, with any leading "/" stripped). Other groups render exactly as before.

### Changed
- `entrypoint.sh` now also exposes `AFFINITIES_EP_UUID` to the React UI through the runtime `config.js` (already used to expose `rootPath`). The new field is `window.__EP_CONFIG__.affinitiesEpUuid`. When the env var is not set, the field is an empty string and the Dashboard highlight is a no-op.

### Backwards compatibility
- UI-only feature plus a small entrypoint addition. The shape of `window.__EP_CONFIG__` only grows (new field, existing field unchanged), so any consumer that ignores unknown keys keeps working.
- When `AFFINITIES_EP_UUID` is not configured or the user has no matching group, the Dashboard renders exactly as before.

## [0.27.3] - 2026-05-14

### Changed
- The `service_type` field on the `POST /services` request model now carries a multi-line description (rendered as markdown in Swagger UI) explaining each of the three canonical service types — API, UI, Trigger — and noting that any other free-text value is accepted up to 50 characters. Single source of truth for the same definitions the registration form exposes.
- "+ New > Service" form: added a "What's this?" expandable block under the Service type select, collapsed by default. When opened, it lists the three canonical types with the same definitions used in the Swagger docs.

### Backwards compatibility
- Prose-only change. No code paths, no API contracts, no payload shapes are altered. Existing `service_type` values keep working.

## [0.27.2] - 2026-05-14

### Changed
- "+ New > Service" form: the "Service type" field is now a select with three canonical options (API, UI, Trigger) plus an Other option that reveals a free-text input. Picking a canonical option submits its exact label as `service_type`; choosing Other submits the value typed into the text input. Leaving the field on "(none)" omits `service_type` from the request, preserving the previous "blank type is fine" behavior.

### Backwards compatibility
- UI-only change. The backend contract for `POST /services` is unchanged — `service_type` is still an optional string up to 50 characters.

## [0.27.1] - 2026-05-14

### Changed
- Search page: the result-scoping toggle is now labelled "My assets" instead of "Only mine". The tooltip on hover ("Show only assets I created") was adjusted to match the new wording. Behaviour is unchanged — the same client-side and server-side filters are still applied.

## [0.27.0] - 2026-05-14

### Added
- "+ New > Dataset" form gains a "Publish to the global catalog after creation" checkbox. When checked, the form first registers the dataset on the local catalog and then chains a publish call to `POST /dataset/{id}/publish`. A helper line below the checkbox tells the user the dataset will not appear in the global catalog until an administrator approves the submission.
- The success banner after submission reflects what actually happened: it mentions both registration and the pending approval when publish was requested, and surfaces any warning returned by the publish endpoint (for example, a name collision that caused PRE-CKAN to publish the dataset under a timestamped variant).
- If registration succeeds but the publish call fails, the form surfaces a non-fatal yellow warning instead of a destructive error: the local dataset is kept and the user is told they can retry from the Search page.

### Backwards compatibility
- All changes are UI-only and additive. No backend changes.
- When the checkbox is left unchecked, the form behaves exactly as it did in 0.26.0 — single registration call against the local catalog.

## [0.26.0] - 2026-05-13

### Added
- Navigation: the "+ New" menu now hosts a "Dataset" entry between "Organization" and "Service", replacing the dedicated "Datasets" entry inside the "Resources" dropdown.
- Search page: dataset result cards whose persisted creator hash matches the authenticated user now expose a "Yours" badge plus two inline actions:
  - **Delete** — opens an inline confirmation panel on the same card; on success the card disappears immediately, on failure a friendly, actionable message is shown.
  - **Publish** — only shown when the dataset has not yet been published (no `extras.status` on the dataset). Opens an inline confirmation panel; on success the card updates to reflect the new status (`submitted`) and the Publish button disappears, on failure a friendly message is shown.
- A shared inline confirmation panel renders both delete and publish flows, with action-specific copy and palette (red for destructive, teal for publish) and a single processing/error path. Only one action can be pending per card at a time.

### Changed
- The Datasets page is now a single-purpose "register a new dataset" form, mirroring the simplified Organizations and Services creation pages. Listing moved to the Search page; deletion and publishing now happen on the dataset result cards (new in this release). Editing, tag/group/license/version inputs and the filter-by-organization controls are dropped from the page; we can revisit them as Search-card actions if it becomes a real ask. The route stays at `/datasets` so deep links keep working.
- The "Datasets" entry has been removed from the "Resources" navigation dropdown; the page is now reached exclusively from "+ New > Dataset".

### Backwards compatibility
- No new public API surface. Dataset deletion goes through the existing `DELETE /resource?resource_id=...` endpoint (datasets are CKAN packages). Dataset publishing goes through the existing `POST /dataset/{id}/publish` endpoint, unchanged since 0.19.0.
- The `/datasets` UI route still exists and still creates datasets; the page only drops the listing/edit/delete/publish features that became redundant once Search took over.
- Datasets registered before the creator-hash feature do not appear under "Only mine" and never expose Delete or Publish actions on Search; no migration is performed.

## [0.25.0] - 2026-05-13

### Added
- Navigation: the "+ New" menu now hosts a "Service" entry next to the existing "Organization" entry, replacing the dedicated "Services" top-level link.
- Search page: service result cards whose persisted creator hash matches the authenticated user expose a "Yours" badge and a "Delete" action. Clicking Delete opens an inline confirmation panel on the same card (no `window.confirm`, no full-screen modal). On success the card disappears immediately; on failure the panel surfaces a friendly, actionable message instead of the raw backend string.

### Changed
- The Services page is now a single-purpose "register a new service" form, mirroring the simplified Organizations creation page. Listing, editing and deletion have moved to the Search page (listing was already there; deletion is new with this release). The route stays at `/services` so deep links keep working.
- The "Services" entry has been removed from the navigation bar; the page is now reached exclusively from "+ New > Service".

### Backwards compatibility
- No new API surface: service deletion goes through the existing dataset-deletion endpoint (services are CKAN packages under the `services` organization).
- The `/services` UI route still exists and still creates services; the page only drops the listing/edit/delete features that became redundant once Search took over.
- Services registered before the creator-hash feature simply do not appear under "Only mine" and never expose a Delete action on Search; no migration is performed.

## [0.24.0] - 2026-05-13

### Added
- Navigation: new "+ New" dropdown replaces the old "Organizations" entry. It currently contains a single "Organization" item that takes the user to the simplified organization-creation page; the menu is wired so adding more entries (Dataset, Service, etc.) later is a single-line change.
- Search page: organization result cards that belong to the authenticated user now show a "Delete" action and a "Yours" badge. Clicking Delete opens an in-line confirmation panel on the card itself (no `window.confirm`, no full-screen modal). On success the card disappears immediately; on failure the panel shows a friendly, actionable error message rather than the raw backend string.
- `DELETE /organization/{name}` accepts a new optional `cascade` query parameter (default `true`, the legacy behavior). When `cascade=false`, the endpoint deletes only the organization and refuses with `409 Conflict` if the organization still owns datasets. The error payload includes the dataset count so callers can render a helpful message. The Search UI always passes `cascade=false`, so users never lose datasets by clicking Delete.

### Changed
- The Organizations page is now a focused "create a new organization" form. The list-and-delete role it played before moved to the Search page (listing was already there; deletion is new). The route stays at `/organizations` so the "+ New > Organization" item lands there.
- The Organizations entry has been removed from the navigation bar; the page is now reached exclusively from "+ New > Organization".

### Backwards compatibility
- The new `cascade` parameter defaults to `true`, matching the legacy "delete the organization and every dataset it owns" behavior. Existing API clients are unaffected.
- The HTTP path and response shape of `DELETE /organization/{name}` are unchanged; `cascade=false` introduces a new `409` response code in addition to the existing `200/400/404`.
- The `/organizations` UI route still exists and still creates organizations; the create-only redesign drops listing/delete features that are now duplicated on Search.

## [0.23.0] - 2026-05-13

### Added
- Search page has a new "Only mine" toggle alongside the existing scope/server filters. When active, every result group (datasets, services and organizations) is restricted to items whose persisted creator hash matches the authenticated user. The toggle relies on the one-way hash that the EP already stores; no PII is involved.
- `GET /organization` accepts a new optional `mine=true` query parameter. When set, the response is filtered server-side to organizations whose `ndp_user_id` extra (CKAN) or top-level `ndp_user_id` field (MongoDB) matches the requester's hash. The response shape stays `List[str]`. Requires a Bearer token; the endpoint stays anonymous-friendly when `mine` is not used.
- `GET /user/info` now also returns the requesting user's own `ndp_user_id` (the same hash that the EP persists alongside resources). The UI uses this so it can filter datasets/services client-side without re-deriving the hash in the browser. Upstream payloads that already carry an `ndp_user_id` are preserved as-is.

### Backwards compatibility
- All changes are additive. No required parameters, no fields removed, no type changes.
- `GET /organization` keeps working without authentication when `mine` is not passed; the response shape is unchanged.
- `GET /user/info` keeps every field the auth service was returning and only adds `ndp_user_id` on top. Clients that ignore unknown fields are unaffected.
- Items registered before the corresponding creator-hash feature simply do not appear under "Only mine"; no migration is performed.

## [0.22.0] - 2026-05-12

### Added
- Organizations created through `POST /organization` now persist the same one-way creator hashes (`ndp_user_id` and `ndp_creator_md5`) that datasets, services, URL, S3 and Kafka registrations already store via `inject_ndp_metadata`:
  - The route used to capture the authenticated `user_info` only to satisfy the auth dependency and then discarded it; it now forwards it to the `create_organization` service, which derives the hashes with the existing helpers (`hash_user_id`/`calculate_md5`).
  - The MongoDB backend persists `ndp_user_id` and `ndp_creator_md5` as top-level fields on the organization document when the request was authenticated.
  - The CKAN backend turns those same hashes into standard CKAN organization extras (so CKAN never receives unknown top-level fields). Any caller-provided extras are preserved and the creator extras are appended.
  - No PII is stored. Only the same hash family already used for datasets — the raw user identity is never persisted.
  - Organizations created before this version stay valid and simply keep no attribution; no migration is performed.

### Changed
- `hash_user_id` and `calculate_md5` are now re-exported from `api.services.metadata_services`, so services other than `inject_ndp_metadata` can reuse them without reaching into the submodule.

## [0.21.0] - 2026-05-12

### Added
- Search page can now also find organizations alongside datasets and services:
  - The mode selector gained a third scope, `Organizations`, in addition to `Datasets` and `Services`
  - The default `All` mode runs the dataset search, the service search and the organization search in parallel, and renders the three result groups together so the user does not need to switch modes and re-run the same query to also see matching organizations
  - Organization cards expose a `View datasets in this org →` action that re-runs the search scoped to that organization (using the existing POST `/search` `owner_org` filter) and switches the mode to `Datasets`, so the user can drill down without leaving the page
  - When the org filter is active, a removable chip ("Filtered by org: X (×)") is shown right under the search bar so the user always sees which scope is applied and can clear it with one click
  - Clicking the chip's clear button restores the unfiltered behavior and keeps the typed term (re-running the broader search if a term is present, or just clearing the page otherwise)
- The search term is now optional when the mode is `Organizations` (the EP's `GET /organization` endpoint already lists every organization on the server when no `name` filter is provided), so the user can browse the full list of organizations without typing anything

### Changed
- Search hero title now reads "Find datasets, services and organizations"
- Results summary now mentions the active organization scope when one is applied

## [0.20.0] - 2026-05-11

### Changed
- The UI landing page is now the Search page instead of the Dashboard. Regular users land directly on the search experience, which matches what they actually need to do on the EP (find datasets and services) without first navigating through a Dashboard that is primarily useful for administrators
- The Dashboard is still available, but its nav entry has been moved to the end of the navigation bar (just before "Access Requests") and is only shown to administrators — the same gate that already controls the "Access Requests" entry
- The "Search" nav entry now points to `/` (the new landing route); `/search` still works as before for backwards compatibility, and `/dashboard` is the new path for the Dashboard view
- Search page redesigned to be cleaner and more complete:
  - Pre-search layout is a centered hero with a large rounded search bar, an inline clear button and an autofocused input, so the page reads as a search experience from the first second
  - After running a search, the hero collapses and the bar moves up so the results take the visible area
  - Mode selector now has three options instead of two: "All" (default — runs the dataset search and the service search in parallel and shows the two result groups), "Datasets" and "Services". This removes the need to switch tabs and run the query twice when looking for "everything matching a term"
  - Results are grouped by type with a section header that shows the count, and each result card uses badges (type, organization, service type) plus a collapsible "Show details" block for resources/endpoints and extras — instead of always rendering the full payload inline
  - The old static "Search Tips" block was removed; its contents were not actionable and competed with the actual results for screen space
  - Error messages no longer abort a multi-mode search: when "All" is selected, a failure in one of the two queries is silently dropped and the other group is still rendered; the page only surfaces an error when every requested query fails

## [0.19.5] - 2026-04-30

### Changed
- Services Registry table: the "Access Service" link no longer points straight at the registered `service_url`. It now goes through the EP API's existing redirect proxy at `/services/redirect/{service_name}`, so every consumption of the registered service stays inside the EP boundary (consistent logging, headers, future auth handling) and the UI no longer hardcodes external URLs in `<a href>` attributes:
  - `BASE_URL` is now exported from the shared API client and consumed in the Services page so the proxy URL is built from the same `rootPath` the axios client uses
  - The link is rendered only when the service has both a usable `service_url` and a `name` (the CKAN-style name is the identifier the backend's `get_service_url` matches against)
  - The hover tooltip now reads "Proxied through <redirect-url> → <service-url>" so the user can see at a glance that the click goes through the EP API and where it ends up
- The Documentation link is intentionally left untouched: documentation typically lives on a different host than the service URL, and the redirect proxy is not designed to forward to arbitrary external URLs

## [0.19.4] - 2026-04-30

### Changed
- Services Registry form: the "Additional Metadata" input no longer requires the user to write JSON
  - Default editor is a guided list of key/value rows with Add/Remove controls, mirroring the "Extras" editor already exposed on the Dataset Management form so the two forms feel like one
  - An "Advanced (JSON)" toggle still exposes the raw textarea for metadata that needs nested or non-text values
  - When editing an existing service, the editor defaults to guided fields if the service's extras (with the service-specific reserved keys already stripped) form a flat primitive map; nested shapes load straight into JSON mode so nothing is dropped
  - Switching back from JSON to simple fields is blocked with an inline message when the JSON is invalid, is not an object, or contains nested/non-primitive values, so the user is never silently downgraded

## [0.19.3] - 2026-04-30

### Fixed
- Services Registry page: dropped the leftover "Controls" card wrapper, the static "Local Server Only" badge and the Refresh button so the layout now mirrors the other resource management pages — the page header is followed directly by the primary "Register Service" button (Dataset Management, Kafka Topics, URL Resources and S3 Resources had already been cleaned up in 0.17.1; Services was missed back then)
- Resource management pages (Dataset Management, Kafka Topics, URL Resources, Services, S3 Resources): the outer primary button used to toggle its label between "Create …" / "Register …" and "Cancel" depending on whether the create form was open, which made two separate "Cancel" buttons visible at once (the outer toggle and the one inside the form's card header). The outer button is now only rendered while the form is closed, so the form's own Cancel button stays as the single way to dismiss the form

## [0.19.2] - 2026-04-30

### Added
- Dataset Management page: a new "Organization" select on the right side of the datasets card header now filters the visible rows by the organization that owns them. The filter runs client-side on the data the page already fetches, so no extra API call is needed:
  - Default value is "All organizations", which keeps the current behavior of showing every dataset
  - When a filter is active, the dataset count next to the title becomes "Datasets (X of Y)" so the user knows how many were hidden
  - When the filter matches no rows, the empty-state copy suggests trying a different organization or going back to the full list, instead of nudging the user to create a new dataset
  - The select reuses the organization name strings the page already fetches for the create/edit form, so the dropdown values match the strings rendered in the table's "Organization" column

## [0.19.1] - 2026-04-30

### Fixed
- Top header: when an admin session showed the "Access Requests" link, the row no longer fit horizontally — "Access Requests" wrapped onto a second line and the Logout button on the right ended up looking misaligned. The header now stays on a single row regardless of which nav items are visible:
  - Every nav link/button label uses `white-space: nowrap` so labels never wrap mid-word
  - Nav and right-cluster gaps tightened from 1.5rem to 1rem; link padding from 0.75rem 1rem to 0.5rem 0.75rem; Logout button padding from 0.75rem 1.5rem to 0.5rem 1rem
  - Inner container max width raised from 1200px to 1400px so the header has more horizontal room before falling back on the tighter sizes

## [0.19.0] - 2026-04-30

### Added
- Dataset Management page: each row whose `extras.status` is not "submitted" now exposes a primary "Publish" action button before the Edit/Delete buttons, so a user can push a local dataset to PRE-CKAN directly from the table without leaving the page (no more Swagger or curl round-trip):
  - The button calls `POST /dataset/{dataset_id}/publish` through a new `generalDatasetAPI.publish` client method
  - Per-row publishing state disables the button and switches its label to "Publishing…" while the request is in flight, so double-clicks cannot fire the publish twice
  - On success the datasets list is refetched and the status icon flips from Home to Clock automatically
  - When the backend had to auto-rename the dataset (because its `name` was already in use in PRE-CKAN), the response's `warning` field is surfaced via the yellow warning banner instead of the green success banner, so the user notices that the published name/title differ from theirs
  - Once a dataset is already submitted the button is hidden, preventing a re-publish that would just create a renamed duplicate

## [0.18.2] - 2026-04-30

### Added
- Dataset Management page: a new "Status" column on the datasets table surfaces each dataset's submission state at a glance, using a small icon instead of the raw status string so the table stays compact:
  - Amber Clock when the dataset has been published to PRE-CKAN (`extras.status === "submitted"`) and is awaiting review
  - Gray Home when the dataset has no status entry (local-only, never published)
  - Gray AlertCircle for any unrecognized status, with the raw value still exposed via the hover tooltip so the row never silently hides state
- Each icon is wrapped in a `title`-bearing span so hovering reveals the underlying status text without cluttering the table

## [0.18.1] - 2026-04-30

### Removed
- Repository root: orphaned `package.json` and `package-lock.json` (legacy `pop-api-frontend` v1.3.0-alpha.2). The actual frontend lives under `ui/` (`ndp-ep-frontend`) and is the only one consumed by the Docker build, so the root-level files were unused and only added confusion about which is the real frontend

## [0.18.0] - 2026-04-29

### Changed
- `POST /dataset/{dataset_id}/publish` no longer fails when the dataset's `name` is already in use in PRE-CKAN. The publish is retried automatically with a timestamp suffix on both `name` and `title`, mirroring the auto-rename behavior of `POST /dataset`:
  - `name` becomes `<original>-<YYYYMMDDHHMMSS>` so it still satisfies CKAN's slug constraint (`^[a-z0-9_-]+$`)
  - `title` becomes `<original> (YYYY-MM-DD HH:MM:SS)` so the rename is obvious to humans
  - The response keeps a `201 Created` status and now also returns the final `name`, `title` and a `warning` field describing the rename (or `null` when no rename happened)
  - The local dataset's `status=submitted` mirror is still applied after the (possibly renamed) publish succeeds, so the originating Endpoint can still tell which datasets are pending review
- Other publish failures (PRE-CKAN disabled, dataset not found locally, organization missing in PRE-CKAN, transport errors) keep their existing semantics and do not trigger the auto-rename retry

## [0.17.3] - 2026-04-29

### Changed
- UI footer: the displayed version is now read at runtime from the backend's OpenAPI document (`info.version` exposed at `/openapi.json`), so it always matches the deployed API and no longer needs a manual bump on every release. While the version is being fetched, or if the request fails, the footer renders a neutral placeholder

### Removed
- UI footer: the "© <year> National Data Platform. All rights reserved." line has been removed; the version row now only shows the "NDP EndPoint" label and the live version badge

## [0.17.2] - 2026-04-29

### Removed
- Dataset Management page: the "Type" column on the datasets table has been removed. The page already filters out URL / S3 / Kafka / Service datasets, so by construction every row was labeled "General" and the column carried no useful signal

## [0.17.1] - 2026-04-29

### Removed
- Dataset Management, Kafka Topics, URL Resources and S3 Resources pages: the "Controls" card that wrapped the create / refresh buttons (and showed a static "📍 Local Server Only" badge) has been removed. The page header now flows directly into the action buttons, which removes visual weight that was not carrying any function

## [0.17.0] - 2026-04-29

### Changed
- `POST /dataset` no longer rejects requests whose `name` (or its derived URL) is already in use. Instead, the dataset is created with an automatic timestamp suffix and the response keeps a `201 Created` status while including a `warning` field that explains the rename:
  - `name` becomes `<original>-<YYYYMMDDHHMMSS>` so it still satisfies CKAN's slug constraint (`^[a-z0-9_-]+$`)
  - `title` becomes `<original> (YYYY-MM-DD HH:MM:SS)` so the rename is obvious to humans
  - The response body now also returns the final `name` and `title` so any consumer (UI, CURL, scripts) can detect and surface the rename
- The previous `409 Conflict` response with a structured `detail` object has been removed from this endpoint, since the duplicate-name case is now handled transparently
- Dataset Management page: when the backend renames a duplicate dataset, the create form now shows a dedicated yellow warning banner prefixed with "WARNING:" instead of the green success banner, so the user immediately notices that the stored `name` and `title` differ from the ones they submitted

### Fixed
- Dataset Management page: creating a dataset that triggered a backend error with a structured `detail` payload used to display the meaningless string "Failed to create dataset: [object Object]". A new helper now flattens structured detail objects into a readable message before showing them to the user

## [0.16.0] - 2026-04-26

### Changed
- Dataset Management page: the "Resources" input on the Create/Edit dataset form no longer requires the user to write JSON
  - Default editor is a guided list of resource cards with URL, Name, Format and Description inputs and Add/Remove controls, mirroring the field set already exposed by the inline resource editor on the dataset detail row
  - An "Advanced (JSON)" toggle still exposes the raw textarea for resources that need fields the simple editor does not show (mimetype, size, …)
  - When editing an existing dataset, each resource is loaded into a card and any non-canonical fields it carries are preserved on save, so a fields-mode round-trip never silently drops data
  - Switching back from JSON to fields is blocked with an inline message when the JSON is invalid, is not an array, or contains non-object items, so the user is never silently downgraded

## [0.15.1] - 2026-04-26

### Fixed
- `example.env` now documents `CKAN_VERIFY_SSL` and `PRE_CKAN_VERIFY_SSL`, the existing settings that toggle TLS certificate verification for the local CKAN and Pre-CKAN instances. Both default to `True` in code, so behavior is unchanged; this only makes the option discoverable for operators running against a self-signed CKAN.

## [0.15.0] - 2026-04-26

### Changed
- Dataset Management page: the "Extras" input on the Create/Edit dataset form no longer requires the user to write JSON
  - Default editor is a guided list of key/value rows with Add/Remove controls, so users unfamiliar with JSON can still attach metadata
  - An "Advanced (JSON)" toggle still exposes the raw textarea for nested or non-text values that the simple fields cannot represent
  - When editing an existing dataset whose extras are a flat primitive map, the editor opens in the guided fields mode pre-populated with the current pairs; nested or non-text values open in the advanced JSON mode instead
  - Switching back from JSON to fields is blocked with an inline message when the JSON is invalid or contains nested/non-text values, so the user is never silently downgraded

### Removed
- UI dead code: the unused client-side `handleSendToPreCkan` flow and the unused `getDatasetTypeBadge` helper in `DatasetManagement` were removed; the Pre-CKAN publish workflow is fully driven from the backend (see 0.14.0)

### Fixed
- Outstanding ESLint warnings in the UI build (`Navigation`, `S3ObjectManager`, `S3Resources`, `Organizations`) were cleaned up so the production build now compiles without warnings

## [0.14.0] - 2026-04-26

### Changed
- `POST /dataset/{dataset_id}/publish` now marks both the local dataset and the Pre-CKAN copy with a `status=submitted` entry in their `extras`, so an Endpoint can tell which of its datasets are pending review and Pre-CKAN reviewers can identify newly submitted datasets in their queue
  - The status is stored as a CKAN-style extra (`{"key": "status", "value": "submitted"}`) alongside any existing extras (`ndp_user_id`, `ndp_group_id`, `ndp_creator_md5`, user-provided extras)
  - Re-publishing a dataset that already had a `status` entry (for example `approved` or `rejected`) replaces it with `submitted`, since this represents a fresh submission to the review queue
  - If creating the dataset in Pre-CKAN fails, the local dataset is left untouched
  - If the local update fails after a successful Pre-CKAN creation, the failure is logged as a warning and the publish still returns success — the Pre-CKAN copy is the source of truth for the review workflow

## [0.13.0] - 2026-04-23

### Added
- Access-request workflow, end-to-end (backend + UI)
  - New `ENABLE_ACCESS_REQUESTS` flag (off by default) so deployments without MongoDB boot unchanged
  - `POST /user/access-requests` lets an authenticated user submit a request with an optional justification; duplicates (existing pending request for the same user) are rejected with 409
  - `GET /user/access-requests` lists pending requests for administrators, with `?status=pending|approved|rejected|all` filter
  - `POST /user/access-requests/{id}/approve` performs the IDP grant using the administrator's own bearer token — either adding the requester to the endpoint group (`grant_type=member`) or also assigning the endpoint admin role (`grant_type=admin`) — and records the decision
  - `POST /user/access-requests/{id}/reject` marks the request as rejected without touching the IDP
  - A new `require_admin` dependency that admits users with either the `ndp_admin` role or the endpoint-specific `{AFFINITIES_EP_UUID}_admin` role
  - A thin client for the NDP AAI API (`add_user_to_group`, `assign_role`, `list_group_members`) so the grant step reuses the administrator's session and no service account is introduced
  - MongoDB-backed persistence in the `access_requests` collection, with the connection string and database name reused from `CatalogSettings` (no new env vars)
  - UI: the AuthGuard 403 screen now offers a "Request access to this Endpoint" button with an optional justification, replaced by a success confirmation once the request is submitted. The user's bearer token is held in memory only for this single call and never persisted to `localStorage`.
  - UI: a new "Access Requests" page, visible in the top nav only to users with the `ndp_admin` or endpoint-scoped `{UUID}_admin` role, lists pending/approved/rejected requests and lets administrators approve (choosing between `member` or `admin` grant, with optional notes) or reject (with optional notes).

## [0.12.0] - 2026-04-22

### Changed
- `ENABLE_GROUP_BASED_ACCESS` now authorizes a user when **any** of the following is true:
  1. The user belongs to one of the groups listed in `GROUP_NAMES` (existing behavior)
  2. The user has the role `ndp_admin`
  3. The user belongs to the group whose name matches `AFFINITIES_EP_UUID`
- When group-based access is disabled the behavior is unchanged — any authenticated user is allowed
- The 403 response body now shows a short user-friendly message ("You do not have permission to access this Endpoint. Please contact the administrator." / "You do not have permission to perform this operation. Please contact the administrator."). The technical details (required role, endpoint group UUID, configured `GROUP_NAMES`) are logged as a backend warning instead of being returned to the user
- `GET /user/info` is now gated by the same authorization rule. When `ENABLE_GROUP_BASED_ACCESS=True`, users that do not satisfy any of the three paths receive 403 Forbidden instead of their profile data, which prevents the UI's AuthGuard from letting them into the app
- The UI credentials login flow now validates the returned token against `/user/info` before storing it, so authorization errors are surfaced at login time rather than after entering the app
- The UI login screen now shows the backend's 403 detail (e.g. "Access forbidden: access to this Endpoint requires …") when the user is not allowed to enter the Endpoint

## [0.11.0] - 2026-04-22

### Added
- Username and password login option on the UI authentication screen
  - New `POST /user/login` endpoint proxies credentials to the configured identity provider and returns the access token plus profile data
  - `AuthGuard` now includes a link below the "Authenticate" button labeled "or use your login / password" that switches the screen to a credentials form (username, password, show/hide toggle); a reciprocal link returns to the access token form
  - On successful login the token is stored in `localStorage` so subsequent requests are authenticated automatically
  - Invalid credentials surface as 401 with the IDP message, IDP outages as 502

## [0.10.11] - 2026-04-13

### Fixed
- `/resources/search` crashed with `AttributeError: 'NoneType' object has no attribute 'lower'` when any resource had `None` values in fields used for filtering (`name`, `url`, `description`, `format`)
  - `dict.get("key", "")` returns the default only when the key is missing; when the key exists with value `None` it returns `None`, breaking the subsequent `.lower()` call
  - Replaced `resource.get("key", "")` with `(resource.get("key") or "")` in all filter branches of `DataCatalogRepository.resource_search`
  - Added regression test covering resources with `None` values across all searchable fields

## [0.10.10] - 2026-04-08

### Fixed
- React asset paths in `index.html` were not rewritten with `ROOT_PATH` prefix
  - Assets like favicon, JS bundles, CSS, and manifest were still referenced as `/ui/...` instead of `{ROOT_PATH}/ui/...`
  - `entrypoint.sh` now rewrites all `"/ui/` references in the built `index.html` at startup
  - Ensures the page loads correctly behind a reverse proxy with any path prefix

## [0.10.9] - 2026-04-08

### Fixed
- Nginx inside the container did not use `ROOT_PATH` for location prefixes
  - `entrypoint.sh` now generates `nginx.conf` dynamically with `ROOT_PATH`-prefixed locations
  - Locations `/ui/`, `/api/`, and `/` become `{ROOT_PATH}/ui/`, `{ROOT_PATH}/api/`, `{ROOT_PATH}/`
  - Also updates the `config.js` script path in the built `index.html` at startup
  - When `ROOT_PATH` is empty, behavior is identical to the previous static config

## [0.10.8] - 2026-04-08

### Fixed
- UI did not use `ROOT_PATH` for API calls when deployed behind a reverse proxy
  - Added `entrypoint.sh` that generates a runtime `config.js` with the `ROOT_PATH` value
  - UI now reads the API base URL from `window.__EP_CONFIG__` instead of build-time env var
  - No rebuild required — just change `ROOT_PATH` in `.env` and restart the container

## [0.10.7] - 2026-04-03

### Fixed
- UI was calling `/general-dataset` endpoint which does not exist in the API
  - Changed UI API client to use the correct `/dataset` path for create, update, and partial update operations
  - Fixes "Failed to create dataset: Not Found" error on the Dataset Management page

## [0.10.6] - 2026-04-03

### Fixed
- JupyterLab Status "Disabled" style now matches Streaming Status style
  - Changed from red error style (`AlertCircle`) to warning style (`MinusCircle`)
  - "Disabled" is not an error — it means the feature is intentionally turned off

## [0.10.5] - 2026-04-03

### Fixed
- Streaming Status card on Dashboard always showed "Connected" even when Kafka is disabled
  - The UI only checked if the API responded, without inspecting the `kafka_connection` field
  - When `KAFKA_CONNECTION=False`, the card now correctly displays "Disabled"
  - Fixed field name mismatch (`host`/`port` vs `kafka_host`/`kafka_port`) that caused "undefined:undefined"

## [0.10.4] - 2026-04-03

### Fixed
- Catalog Status card on Dashboard was permanently stuck on "Checking..." instead of showing "Connected"
  - Status endpoints were incorrectly listed as public, so requests were sent without the auth token
  - The backend requires authentication, causing silent 401 errors that left the status unresolved
  - Removed status endpoints from the public endpoints list so the Bearer token is always sent

## [0.10.3] - 2026-04-02

### Fixed
- Test token now returns a human-readable username ("Test User") in the Dashboard's Current User section
- Test token user no longer includes placeholder groups, matching a realistic no-groups scenario

## [0.10.2] - 2026-04-02

### Removed
- Removed API Connection Status panel from the login screen
  - No longer shows API version, frontend version, or compatibility checks
  - Login screen now displays only the token input form for a cleaner experience
  - Removed version comparison logic and related constants from AuthGuard

## [0.10.1] - 2026-04-02

### Fixed
- Logout now redirects to `/ui/` instead of `/` so the AuthGuard login screen is shown correctly
  - Fixed redirect in `AuthStatus.js` and `Navigation.js`
  - Previously, logout sent users to the server root instead of the UI login screen

## [0.10.0] - 2026-03-30

### Added
- Integrated React frontend (NDP-EP Admin Console) into the monorepo under `ui/`
  - Dashboard, Organizations, Datasets, Services, Search pages
  - S3 bucket/object management
  - Kafka topics and URL resources management
  - AuthGuard with JWT token validation and API version check
- Multi-stage `Dockerfile.allinone` for all-in-one deployment
  - Stage 1: Node 18 builds the React frontend
  - Stage 2: Python 3.13 + nginx + supervisord serves both API and UI
- `nginx.conf` reverse proxy configuration
  - UI served at `/ui/` as static files with SPA routing
  - API accessible at `/` and `/api/` via proxy to uvicorn

### Changed
- `docker-compose.yml` now uses `Dockerfile.allinone` by default
- Removed dependency on external `rbardaji/ndp-ep-frontend` Docker image

## [0.9.0] - 2026-03-12

### Added
- Add `ndp_creator_md5` field for catalog alignment with official NDP catalog

## [0.8.0] - 2026-03-03

### Added
- New endpoint `POST /dataset/{dataset_id}/publish` to copy datasets from local catalog to PRE-CKAN
  - Copies dataset metadata and all associated resources
  - Proper error handling for disabled PRE-CKAN and duplicate names
  - Unit tests for all scenarios
- New `PRE_CKAN_ORGANIZATION` environment variable
  - When set, overrides the owner_org when publishing to PRE-CKAN
  - Required when PRE-CKAN API credentials are tied to a specific organization
  - Local catalog can use any organization; PRE-CKAN uses the configured one

## [0.7.2] - 2026-02-23

### Added
- Create affinity triples when registering datasets and services
  - New `create_affinity_triple()` method in AffinitiesClient
  - Automatic POST to `/affinities` endpoint after dataset registration
  - Automatic POST to `/affinities` endpoint after service registration
  - Creates triples linking datasets/services with their hosting endpoint

## [0.7.1] - 2026-02-19

### Added
- Store Affinities UUID in dataset extras (`ndp_affinity_uuid`) after registration
- Store Affinities UUID in service extras (`ndp_affinity_uuid`) after registration
- UUIDs enable cross-referencing between local catalog and Affinities API

## [0.7.0] - 2026-02-18

### Added
- NDP Affinities integration for automatic registration of datasets and services
  - New configuration: `AFFINITIES_ENABLED`, `AFFINITIES_URL`, `AFFINITIES_EP_UUID`, `AFFINITIES_TIMEOUT`
  - AffinitiesClient module for async HTTP communication with Affinities API
  - Automatic dataset registration in Affinities on `POST /dataset`
  - Automatic service registration in Affinities on `POST /services`
  - Automatic endpoint relationships created for datasets and services
  - Non-blocking integration: Affinities errors don't affect main operations
  - Documentation: `docs/affinities-integration.md`

## [0.6.1] - 2026-02-12

### Changed
- Version bump for Docker image release

## [0.6.0] - 2026-02-02

### Added
- MongoDB full-text search with text indexes
  - Text index on `title`, `tags`, and `notes` fields with weighted relevance (title: 10, tags: 5, notes: 1)
  - Uses MongoDB `$text` operator for efficient full-text search
  - Relevance-based sorting using `$meta: "textScore"`
  - 10-100x performance improvement over regex-based search for large datasets
  - Built-in stemming, stop words, and case-insensitive matching
  - Backward compatible with Solr-style field queries (`field:value`)
- Comprehensive test suite for MongoDB full-text search functionality

### Changed
- MongoDB `package_search` now uses `$text` operator for simple text queries instead of regex
- Search results are sorted by relevance score when using full-text search

## [0.5.3] - 2025-12-27

### Changed
- Renamed `ENABLE_ORGANIZATION_BASED_ACCESS` to `ENABLE_GROUP_BASED_ACCESS`
- Added `GROUP_NAMES` environment variable for comma-separated list of allowed groups
- Authorization now checks if user belongs to any group in `GROUP_NAMES` instead of single organization
- Backward compatibility maintained with function aliases

## [0.5.2] - 2025-12-22

### Added
- Installation script (`install.sh`) for fresh Ubuntu systems
  - Interactive configuration prompts
  - Automatic Docker installation
  - Environment file generation with overwrite protection
- Infrastructure services reporting to federation metrics
  - `jupyterlab_enabled` + `jupyterlab_url`
  - `kafka_enabled` + `kafka_host` + `kafka_port`
  - `s3_enabled`
  - `pre_ckan_enabled`
- Docker Compose profiles for optional services
  - `mongodb`: MongoDB + Mongo Express
  - `kafka`: Kafka + Zookeeper + Kafka UI
  - `s3`: MinIO
  - `jupyter`: JupyterLab
  - `pelican`: Pelican Federation services
  - `frontend`: NDP-EP Frontend
  - `full`: All services

### Changed
- Docker Compose now starts only the API by default
- Healthcheck endpoint changed from `/status/` to `/` (status requires auth)

## [0.5.1] - 2025-12-22

### Fixed
- Added authentication requirement to all `/status` endpoints
- Fixed tests for `resource_patch` method in base repository
- Fixed SSL verification test to use explicit configuration

## [0.5.0] - 2025-12-08

### Added
- Resource management endpoints by ID only (no dataset_id required)
  - `GET /resource/{resource_id}` - Get resource by ID
  - `PATCH /resource/{resource_id}` - Update resource by ID
  - `DELETE /resource/{resource_id}` - Delete resource by ID
- Resource search endpoint with filtering capabilities
  - `GET /resources/search` - Search resources across all datasets
  - Supports filters: `q` (general), `name`, `url`, `format`, `description`
  - Pagination with `limit` and `offset` parameters
  - Results include parent dataset context (dataset_id, dataset_name, dataset_title)
- MongoDB-optimized `resource_search` implementation in repository layer

## [0.4.1] - 2025-12-07

### Added
- SSL verification toggle for CKAN connections
  - `CKAN_VERIFY_SSL` environment variable (default: True)
  - `PRE_CKAN_VERIFY_SSL` environment variable (default: True)
  - Allows disabling SSL certificate verification for self-signed certificates
  - Fixes SSL errors when connecting to CKAN instances with self-signed certs

### Changed
- Refactored URL normalization into `_normalize_url` helper method in ckan_settings

## [0.4.0] - 2025-11-27

### Added
- New endpoint to delete individual resources from a dataset
  - `DELETE /dataset/{dataset_id}/resource/{resource_id}` removes a single resource
  - Dataset and other resources remain intact
  - Supports both local and pre_ckan server parameters
  - New service function `delete_resource()` in dataset_services
- New endpoint to partially update individual resources (PATCH)
  - `PATCH /dataset/{dataset_id}/resource/{resource_id}` updates only specified fields
  - Supports updating name, url, description, format
  - New `resource_patch` method in repositories (CKAN and MongoDB)
  - New service function `patch_resource()` in dataset_services

### Fixed
- ROOT_PATH now properly propagates to Swagger UI requests (fixes #23)
  - Added servers configuration to OpenAPI schema when ROOT_PATH is set

### Documentation
- Added link to "Adding New Catalog Backends" documentation in README (fixes #22)

## [0.3.4] - 2025-11-27

### Fixed
- Use purge instead of delete for CKAN datasets and organizations
  - Changed `package_delete` to use `dataset_purge` for permanent deletion
  - Changed `organization_delete` to use `organization_purge` for permanent deletion
  - CKAN's soft-delete left datasets in database, preventing organization deletion
  - Now datasets and organizations are completely removed, enabling proper cleanup

## [0.3.3] - 2025-11-27

### Fixed
- Fixed AttributeError in service routes when using CKAN backend
  - Service routes accessed `repository.ckan_instance` but CKANRepository stores client as `self.ckan`
  - Affected endpoints: POST /services, PUT /services/{id}, PATCH /services/{id}

## [0.3.2] - 2025-11-12

### Fixed
- **Critical: MongoDB organization search compatibility** - Fixed search by organization name in MongoDB backend
  - MongoDB stores `owner_org` as UUID, but CKAN allows searching by organization name
  - Added automatic organization name → UUID resolution in all search paths (q, fq, fq_list)
  - Ensures `{"owner_org": "services"}` searches work identically in MongoDB and CKAN backends
  - Maintains full backward compatibility with existing code

## [0.3.1] - 2025-11-12

### Fixed
- Fixed MongoDB repository `owner_org` expansion issue where services and datasets showed `owner_org: null` in search results
  - Added automatic expansion of `owner_org` UUID to full `organization` object in `package_search` method
  - Maintains CKAN API compatibility by providing organization details (id, name, title, description) in search results
  - All services now correctly display their associated organization

### Added
- Sample data seeding script (`seed_sample_data.py`) for development and demo purposes
  - Creates 4 organizations (services, marine-research, climate-monitoring, biodiversity-lab)
  - Seeds 5 real public API services (Dog Breed, Cat Facts, JSONPlaceholder, Public Holidays, Open-Meteo Weather)
  - Creates S3 buckets and uploads sample data files with real content
  - Includes cleanup functionality to avoid duplicates
- CHANGELOG.md to track all project changes following Keep a Changelog format

## [0.3.0] - 2025-01-10

### Added
- Pelican federation integration for data discovery across federated origins
  - New Pelican repository (`api/repositories/pelican_repository.py`) for federation access
  - Pelican service layer for federation operations
  - Pelican API endpoints for federated dataset discovery
  - Unified download helper with Pelican support
  - Pelican configuration variables and conditional route integration
  - Pelican Origin configuration file
  - Docker Compose services for Pelican federation (origin, cache, director)
- Comprehensive test suite for Pelican routes
- Pelican federation integration documentation

### Changed
- Docker Compose stack now includes Pelican services (optional)
- Enhanced metrics payload with catalog data and configurable interval
- Added `ep_name` and `metrics_interval` to status endpoint
- Updated metrics format for better observability

### Fixed
- Implemented repository pattern for search functions to support MongoDB
- Ensured `LOCAL_CATALOG_BACKEND` is respected in service routes
- Ensured 'services' organization exists on startup

## [0.2.0] - 2024-12-15

### Added
- FastAPI-MCP integration for AI agent communication
  - MCP (Model Context Protocol) server mounted at `/mcp` endpoint
  - AI agents can discover and invoke all API operations automatically
  - Full API surface exposed as MCP tools
- AI agent integration documentation
- Complete Docker Compose stack with web interfaces
  - MongoDB Express for database management
  - Kafka UI for stream monitoring
  - MinIO Console for S3 storage management
  - JupyterLab for interactive data analysis
- Background metrics task with configurable interval
  - System metrics (CPU, memory, disk, public IP)
  - Catalog statistics (dataset count, service count)
  - Service registry information
  - Automatic posting to federation metrics endpoint

### Changed
- Updated Python base image from 3.9 to 3.13
- Improved metrics task with enhanced payload structure
- Updated README with new configuration and metrics information
- Added configurable API root path for flexible deployment

### Fixed
- Full metrics handler updated to support new system metrics format

## [0.1.0] - 2024-11-01

### Added
- Initial release of NDP-EP API
- Repository pattern architecture for catalog abstraction
  - Abstract base repository (`DataCatalogRepository`)
  - CKAN repository implementation
  - MongoDB repository implementation
  - Factory pattern for runtime backend selection
- Three catalog types support:
  - Local catalog (configurable: CKAN or MongoDB)
  - Global catalog (CKAN, read-only)
  - PreCKAN catalog (CKAN staging)
- Core API functionality:
  - Dataset management (CRUD operations)
  - Resource management (URL, S3, Kafka)
  - Organization management
  - Service registry
  - Federated search across catalogs
- S3 integration with MinIO
  - Bucket management
  - Object upload/download
  - Presigned URLs
  - Metadata operations
- Kafka integration
  - Topic-based dataset ingestion
  - Stream metadata management
- Authentication and authorization
  - Bearer token authentication
  - Organization-based access control
  - User information endpoints
- Health checks and status endpoints
- Comprehensive API documentation (OpenAPI/Swagger)
- Docker support with multi-stage builds
- Logging with rotation
- Environment-based configuration

### Infrastructure
- Docker Compose setup for local development
- MongoDB backend for local catalog
- MinIO for S3-compatible storage
- Apache Kafka for streaming data
- Zookeeper for Kafka coordination

---

## Version Schema

This project uses [Semantic Versioning](https://semver.org/):
- **MAJOR** version: Incompatible API changes
- **MINOR** version: New functionality in a backwards compatible manner
- **PATCH** version: Backwards compatible bug fixes

## Categories

Changes are grouped into the following categories:
- **Added**: New features
- **Changed**: Changes in existing functionality
- **Deprecated**: Soon-to-be removed features
- **Removed**: Removed features
- **Fixed**: Bug fixes
- **Security**: Security vulnerability fixes
