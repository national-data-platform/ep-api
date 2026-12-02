# Configuration reference (`.env`)

NDP-EP is configured entirely through environment variables, normally placed in
a `.env` file next to `docker-compose.yml`. The annotated template is
[`example.env`](../example.env) — copy it to `.env` and edit.

This page explains **every** variable: what it is, what it controls, where to get
its value, and whether you need it. Booleans are `True` / `False`.

- **Required** = the Endpoint will not work correctly without it for the feature it
  controls.
- **Optional** = safe to leave at its default.
- Unknown variables are ignored (settings allow extras), so a shared `.env` across
  components is fine.
- Defaults below are the defaults **in the code** (`api/config/`). `example.env`
  sets several of them differently (it is written as a demo with most features
  on), and the installer writes its own values; see
  [installing-with-the-script.md](installing-with-the-script.md).
- Settings are read once, when the API starts. Changing one needs a container
  restart (`docker compose up -d` recreates it when `.env` changed).

### Where the values are read from

Most variables are read by `pydantic-settings` classes in `api/config/`, which
take them from the process environment and, failing that, from a `.env` file in
the working directory. A few are read **only from the process environment**:

- `PELICAN_*` (including `PELICAN_ENABLED`) and `NETBIRD_*`, read with
  `os.getenv`;
- `OTEL_*` (its settings class does not read `.env`);
- the values `entrypoint.sh` uses to generate the nginx and UI configuration
  (`ROOT_PATH`, `AFFINITIES_EP_UUID`, `OIDC_*`).

Inside the container this makes no difference: `docker-compose.yml` loads `.env`
into the container's environment (`env_file: .env`). It matters when uvicorn is
run directly from a checkout, where those variables must be exported in the
shell.

### Minimum to get started (connect to the National Data Platform)

You really only need to set:

- `KEYCLOAK_URL` → the platform's identity provider (so logins work).
- `OIDC_SERVICE_CLIENT_ID` → this Endpoint's Keycloak client (so permissions can be
  decided); the installer sets it from the Federation registration.
- `LOCAL_CATALOG_BACKEND` → `none` for an Endpoint that stores nothing locally,
  or `mongodb`/`ckan` plus that backend's variables.
- `CKAN_LOCAL_ENABLED=True` → if this EP should allow publishing (not read-only);
  `False` with `LOCAL_CATALOG_BACKEND=none`.
- `ORGANIZATION`, `EP_NAME` → how your EP identifies itself.
- `TEST_TOKEN` → leave it blank (the default) in any deployment reachable by
  others (see below).

Everything else turns optional features on/off.

---

## Docker Compose

#### `EP_API_PORT`
*Optional · default: `8002`.*
Host port the `api` service publishes the container's port 80 on
(`"${EP_API_PORT:-8002}:80"` in `docker-compose.yml`). It is read by Docker
Compose, not by the API, so it must be in the shell environment or in the
`.env` next to `docker-compose.yml` when you run `docker compose`. The installer
takes it from its "Port to publish the Endpoint on" prompt (or `--ep-api-port`),
passes it on the `docker compose` command line and, since 0.34.69, writes it to
`.env`, so a later `docker compose up` run by hand publishes on the same port.
An Endpoint installed earlier has no `EP_API_PORT` in `.env` and moves to 8002
on such a restart unless it is set again or the installer is run again (with
`--no-start` the installer prints the full command instead of running it).

---

## General / API

#### `ROOT_PATH`
*Optional · default: empty (served at `/`).*
URL path prefix when the EP runs behind a reverse proxy at a sub-path (e.g.
`/ep-api`). With it set, the UI is served at `${ROOT_PATH}/ui/` and the API at
`${ROOT_PATH}/` (and `${ROOT_PATH}/api/`). nginx passes the full path to the API
and FastAPI's `root_path` removes the prefix (since 0.34.45), so redirects keep
it. Write it with a leading slash and no trailing slash: `/ep-api`, not
`ep-api/`.
**Where:** match the path your reverse proxy mounts the EP at; leave empty if it
is served at the domain root.

#### `ORGANIZATION`
*Optional · default: `Unknown Organization`.*
Display name of the organization running this Endpoint (shown in the UI and
reported to Federation). **Where:** you choose it.

#### `EP_NAME`
*Optional · default: `Unknown EP`.*
Display name of this Endpoint (UI + Federation registry). **Where:** you choose it.

#### `IS_PUBLIC`
*Optional · default: `True` (the installer writes `False` unless the Federation
registration says the Endpoint is listed).*
Whether this Endpoint reports to the Federation. With `True` the periodic
metrics report is POSTed to `METRICS_ENDPOINT`; with `False` it is still
collected and written to the log, and nothing leaves the Endpoint. It is also
shown in `GET /status/`. It does not control who can read the Endpoint's data.
**Where:** `True` only for an Endpoint registered with the Federation; the
installer derives it from the "List this Endpoint on the platform?" answer.

#### `USE_JUPYTERLAB` / `JUPYTER_URL`
*Optional · defaults: `False` / `https://jupyter.org/try-jupyter/lab/`.*
Show a "JupyterLab" link in the UI and where it points. `USE_JUPYTERLAB=True`
also mounts `GET /status/jupyter` and adds the URL to `/status/` and the metrics
report; the API never calls it. **Where:** set `USE_JUPYTERLAB=True`
and `JUPYTER_URL` to your JupyterLab instance if you offer one.

#### `JUPYTER_TOKEN`
*Optional · default: empty.*
Token of the JupyterLab that `docker-compose.yml` starts with the `jupyter` or
`full` profile; the API does not read it. Left empty, JupyterLab generates a
random token at start (`docker compose logs jupyterlab | grep token`).
**Where:** set it only if you want a fixed token, and never a published value.

#### `SWAGGER_TITLE` / `SWAGGER_DESCRIPTION` / `SWAGGER_VERSION`
*Advanced · usually leave default.*
Metadata shown on the `/docs` (Swagger) page. `SWAGGER_VERSION` tracks the release
and normally should not be overridden.

---

## Authentication & access (AAI)

#### `KEYCLOAK_URL`
*Required · default: `https://idp.nationaldataplatform.org`.*
The identity provider's host. The EP derives the two URLs it needs from it:

- `<KEYCLOAK_URL>/api`, the **AAI API**: every authenticated request sends
  `POST <KEYCLOAK_URL>/api/information` with `{"token": "<token>"}` to read
  who the user is (`sub`, `username`); username/password login is proxied
  to `/api/user/login`, and access-request approval calls
  `/api/client/login` and `/api/group/add-user` (see
  [roles-and-permissions.md](roles-and-permissions.md#4-aai-api-for-group-management)).
  On routes that need a tier, Keycloak's decision
  call checks the token too.
- `<KEYCLOAK_URL>/realms/<AUTHZ_REALM>`, the **realm** permissions are asked
  of (see `OIDC_SERVICE_CLIENT_ID`), and the one users sign in to with
  [Identity provider sign-in](#identity-provider-sign-in-optional-off-by-default).

The `roles` and `groups` the AAI API returns are shown by `/user/info` but
**not used for permissions**. `AUTH_API_URL`, the old name (the full
`…/temp/information` URL), is still read when `KEYCLOAK_URL` is not set; only
its host is used.
**Where:** your NDP/AAI administrator. For the central platform use the default;
for a self-hosted one, its host.
The installer always writes it: `--auth-api-url`, else the remembered or typed
value, else the Federation's `auth_api_url`, else the test identity provider for
`--env test` and production otherwise, keeping only the host (see
[install/README.md](../install/README.md)).

#### `OIDC_SERVICE_CLIENT_ID`
*Required for any guarded route · default: empty.*
This Endpoint's Keycloak client, whose permission gates decide every
permission: for each guarded route the EP asks Keycloak, with the caller's
token, whether they pass `admin-area`, `editor-area` or `viewer-area` on this
client (UMA grant, `response_mode=decision`; no client secret). Empty, every
guarded route answers `403` and `/user/info` reports `effective_role: none`.
Set, it also makes `/user/info` (the UI's entry check) require a tier, so a
user with no level on the Endpoint is turned away and offered the
access-request form, and it names the group access requests are approved
into, `ndp_ep/<OIDC_SERVICE_CLIENT_ID>`. Empty, any authenticated user enters the UI.
See [roles-and-permissions.md](roles-and-permissions.md).
**Where:** the installer writes it from the Federation registration
(`ep-<config-id>`), only when the registration names this Endpoint's own
client. When the registration names `default-ep-client`, the client was never
created on the Federation (sci-ndp/ndp-federation#138), so the installer
warns and leaves this empty. The same client is the Endpoint's service client,
with `OIDC_SERVICE_CLIENT_SECRET`; see
[The Endpoint's service client](#the-endpoints-service-client-set-by-the-installer).

#### `AUTHZ_REALM`
*Optional · default: `NDP`.*
The realm the decisions are asked of, on `KEYCLOAK_URL`
(`https://idp.nationaldataplatform.org/realms/NDP` for the default). It must be the realm that issued the users' tokens: Keycloak answers
`401` for a token it did not issue, and so does the EP.
**Where:** the installer writes it from the registration.

#### `TEST_TOKEN`
*Optional · dev only · default: empty (off).*
A fixed token the EP accepts without contacting AAI or Keycloak. **Whoever
presents it is signed in as a platform administrator** (`sub: test_user`): it
passes every permission gate and the entry check, with or without
`OIDC_SERVICE_CLIENT_ID`. Empty, it is off: no token, not even an empty one, matches
it. The installer always writes it empty. Before 0.34.65 the default and
`example.env` were `testing_token`, a public value, so an Endpoint installed
earlier accepts it until its `.env` is changed (see the security checklist in
`docs/operations.md`).
**Where:** you set it for local development only, e.g.
`TEST_TOKEN=testing_token`. **Never set it on an Endpoint others can reach.**

`ENABLE_GROUP_BASED_ACCESS` and `GROUP_NAMES` are gone: the entry check
follows `OIDC_SERVICE_CLIENT_ID`, and the Endpoint's group is derived from it.
`ENABLE_GROUP_BASED_ACCESS` is ignored if still set. `GROUP_NAMES` is read
only when `OIDC_SERVICE_CLIENT_ID` is empty, so an Endpoint installed before the
client setting existed keeps its permissions: an entry `ndp_ep/ep-<config-id>`
gives `OIDC_SERVICE_CLIENT_ID=ep-<config-id>`, and the log asks to set it.

> **Tiers** (`viewer` / `writer` / `admin`) are **not** set here — they are the
> user's level in the Endpoint's group, and Keycloak decides on them. See
> [roles-and-permissions.md](roles-and-permissions.md).

---

## Identity provider sign-in (optional, off by default)

By default the UI login screen offers two ways in: paste an access token, or
type a username and password. Both assume the user holds a credential that
lives in the realm itself.

Users who arrive through a **federated provider** configured on the realm —
CILogon (institutional credentials), EarthScope, ORCID — do not. They have no
password in the realm, so the username/password form cannot work for them, and
their only route in is to sign in on the platform's own site, find their access
token and paste it by hand.

Turning this on adds a **third** button that sends the user to the identity
provider's own login page, where those providers appear. It uses the OAuth
Authorization Code flow with the Endpoint's own client, the confidential
client a Federation registration creates,
[`OIDC_SERVICE_CLIENT_ID`](#oidc_service_client_id), whose secret stays on the
server. Users sign in to the realm the client is in, `AUTHZ_REALM` on
[`KEYCLOAK_URL`](#keycloak_url). Turning it on takes `OIDC_ENABLED=True`,
[`OIDC_REDIRECT_URI`](#oidc_redirect_uri), and the client's id and secret.

How a sign-in goes:

1. The button sends the browser to the realm's login page with the client id,
   `OIDC_REDIRECT_URI` and a random `state` (plus PKCE on https).
2. The user signs in there (CILogon, ORCID, …). Keycloak redirects the browser
   to `OIDC_REDIRECT_URI` with a one-time code.
3. The UI checks `state` and sends the code to `POST /user/oidc/token`.
4. The API redeems the code at Keycloak's token endpoint with the client's
   secret and `OIDC_REDIRECT_URI`, and returns only the access token.
5. The UI uses the token like a pasted one: `/user/info` checks it, and the
   client's permission gates set the role.

See [the sequence diagram](sequence-diagrams/signing-in-through-ndp.md). The
other two methods are unchanged and remain available either way.

#### `OIDC_ENABLED`
*Optional · default: `False`.*
Master switch. While `False`, the login screen behaves exactly as before and
none of the other sign-in settings are read. **Where:** you decide.

#### `OIDC_REDIRECT_URI`
*Required when `OIDC_ENABLED=True`.*
This deployment's callback URL as users' browsers reach it,
`<scheme>://<host>[:<port>]<ROOT_PATH>/ui/auth/callback`, e.g.
`https://my-endpoint.example.org/ep-api/ui/auth/callback`; the UI recognizes
no other path as the return from the login page. The API redeems codes for
this URL only, so a code the identity provider sent anywhere else cannot be
redeemed with this Endpoint's secret: the clients the Federation creates
accept any redirect URI. **Where:** you decide.

#### `OIDC_SCOPE`
*Optional · default: `openid profile email`.*

#### `OIDC_BUTTON_LABEL` / `OIDC_HELP_TEXT`
*Optional · defaults: `Sign in with your identity provider` / empty.*
Wording for the button and the line under it. The defaults are
provider-neutral on purpose: only the deployment knows which providers its
realm offers. Naming providers the realm does **not** have is worse than
saying nothing, so `OIDC_HELP_TEXT` shows no second line while empty.

### What the client needs in Keycloak

The client a Federation registration creates already has the first two.

1. **The standard (authorization code) flow.**
2. **This deployment's callback URL, `OIDC_REDIRECT_URI`, as a valid redirect
   URI.** The clients the Federation creates accept any redirect URI (`*`).
3. **The `sub` claim in access tokens.** The AAI API looks the user up by
   `sub`. Since Keycloak 24 that claim comes from the built-in `basic` client
   scope, and a realm imported from an older export may not have `basic` among
   its default scopes — in which case a freshly created client silently mints
   tokens without `sub`. Assign the scope to the client explicitly.

### Over plain http

Sign-in works, without PKCE: browsers only expose the crypto API that PKCE
needs in secure contexts (https, `localhost`). The login page then sends the
code only to `OIDC_REDIRECT_URI`, and the UI redeems it at once and checks
`state`, but a code that leaked on the way could be redeemed by whoever holds
it until it is used or expires (one use, about a minute). Over plain http the
access token crosses the network unencrypted anyway, as passwords and pasted
tokens do.

### The Endpoint's service client (set by the installer)

Registering an Endpoint with the Federation creates a **confidential**
Keycloak client for it, `ep-<config-id>`, and the Federation hands its id and
secret to the Endpoint's owner. Its id, [`OIDC_SERVICE_CLIENT_ID`](#oidc_service_client_id),
names the client whose gates decide every permission; with its secret, the
Endpoint's backend also gets client-credentials tokens from the identity
provider (issue #412).

Approving an access request needs it: the AAI adds a user to the Endpoint's
group, `ndp_ep/ep-<config-id>`, only when the call carries a token of that
group's own client in `X-Client-Assertion`, unless the approving admin holds
`ndp_admin`. Without the secret, or with a wrong one, approval answers 503.

With `OIDC_ENABLED=True`, users also sign in with it
(see [Identity provider sign-in](#identity-provider-sign-in-optional-off-by-default)).
The browser then learns its id; its secret never reaches the browser.

#### `OIDC_SERVICE_CLIENT_SECRET`
*Optional · default: empty · secret.*
The client's secret. The installer copies it from the registration without
printing it (a `--dry-run` shows `(set, not shown)`). Keep it private.
**Where:** the installer; otherwise the Endpoint's registration on the
Federation (`GET /ep/{config-id}`, as the Endpoint's admin).

---

## Local catalog (where this EP stores its data)

#### `LOCAL_CATALOG_BACKEND`
*Required · default: `ckan`.*
Backend for **this EP's own** catalog: `ckan`, `mongodb` or `none`. (The global
and Pre-CKAN catalogs always use CKAN regardless.) `none` is an Endpoint that
stores nothing locally: no MongoDB or CKAN is needed, the registration, update,
delete and resource routes are not mounted, `/ready` reports the local catalog
as `disabled`, and the metrics report counts no datasets or services. It still
authenticates users, searches the global catalog and reports to the Federation.
The value is case-insensitive; anything else makes every local-catalog call fail
with "Unsupported catalog backend". **Where:** you choose — `none` is the
installer's default, `mongodb` is the simplest to self-host, `ckan` if you
already run a CKAN.

#### `CKAN_LOCAL_ENABLED`
*Optional · default: `False`.*
Master switch for the local catalog, for **any** backend. With `False` the
routes that write to it (create/update/delete organizations, datasets,
resources) and the resource routes are not mounted, `GET /search?server=local`
answers 400, `/ready` does not probe the local catalog, and the `services`
organization is not created at startup. *(The name keeps "CKAN" for historical
reasons; it applies to MongoDB too.)* **Where:** set `True` if this EP should
accept publishing; keep `False` with `LOCAL_CATALOG_BACKEND=none`.

### CKAN backend — only if `LOCAL_CATALOG_BACKEND=ckan`

#### `CKAN_URL`
*Required (CKAN backend) · default: `http://localhost:5000`.*
Base URL of your CKAN instance. **Where:** your CKAN deployment URL.

#### `CKAN_API_KEY`
*Required (CKAN backend) · default: `your-api-key` (a placeholder).*
API key used to write to CKAN. The metrics report includes whether a key other
than the placeholder is set (`ckan_api_key_configured`), never the key itself. **Where:** in CKAN, log in → your user profile →
**API Tokens** → create a token.

#### `CKAN_VERIFY_SSL`
*Optional · default: `True`.*
Verify CKAN's TLS certificate. **Where:** set `False` only for self-signed/dev
CKAN instances (less secure). The installer sets it to `False` for the CKAN it
installs, which serves a self-signed certificate, and says so on every run: the
traffic is still encrypted, but the Endpoint does not check whom it talks to.
That is acceptable when CKAN runs on the same host or a private network; to
turn verification on, give that CKAN a certificate the Endpoint trusts and set
`True`.

#### `CKAN_GLOBAL_URL`
*Optional · default: `https://nationaldataplatform.org/catalog`.*
Read-only global NDP catalog the EP can search alongside the local one.
**Where:** leave the default for an Endpoint of the production platform. For
a test, staging or self-hosted platform, its own portal's catalog
(`<portal-url>/catalog`); the installer writes it with `--ckan-global-url`.

### MongoDB backend — only if `LOCAL_CATALOG_BACKEND=mongodb`

#### `MONGODB_CONNECTION_STRING`
*Required (MongoDB backend) · default: `mongodb://localhost:27017`.*
MongoDB connection URI for the local catalog, and also for the access-request
store whatever the catalog backend is. **Where:** your MongoDB. With the
bundled Compose (`--profile mongodb`) use
`mongodb://admin:<MONGODB_ROOT_PASSWORD>@mongodb:27017`; the installer writes it.

#### `MONGODB_ROOT_PASSWORD`
*Bundled MongoDB only · default: `admin123`.*
Root password `docker-compose.yml` creates the bundled MongoDB with
(`${MONGODB_ROOT_PASSWORD:-admin123}`, also used by mongo-express). The
installer generates one per installation and keeps it in
`.env.install-state`; an Endpoint whose MongoDB was created with `admin123`
keeps it, because its data only opens with it (see
[operations.md](operations.md#changing-the-bundled-mongodb-password)). It only
takes effect when the MongoDB data volume is created.

#### `MONGODB_DATABASE`
*Optional · default: `ndp_local_catalog`.*
Database name used for the local catalog. **Where:** you choose.

### Pre-CKAN (optional staging catalog)

#### `PRE_CKAN_ENABLED`
*Optional · default: `False`.*
Enable a Pre-CKAN staging target (publish to a review instance before the global
catalog).

#### `PRE_CKAN_URL` / `PRE_CKAN_API_KEY` / `PRE_CKAN_VERIFY_SSL` / `PRE_CKAN_ORGANIZATION`
*Required only if `PRE_CKAN_ENABLED=True`. Code defaults: `https://ndp-test.sdsc.edu/catalog2`,
empty, `True`, empty.*
URL (`http://` is prepended when it has no scheme), API key (same place as
`CKAN_API_KEY`, but on the Pre-CKAN instance), TLS verification, and the
organization all staged datasets are published under (overrides their
`owner_org`). `/ready` reports Pre-CKAN `disabled` while the URL or the key is
empty, and reports `organization_configured`. **Where:** a registered Endpoint
gets all four from the Federation registration through the installer
(`PRE_CKAN_ORGANIZATION=ep-<config-id>`); otherwise from whoever operates your
Pre-CKAN.

---

## S3 / object storage (MinIO)

#### `S3_ENABLED`
*Optional · default: `False`.*
Mounts the `/s3/buckets/…` and `/s3/objects/…` routes (all of them require the
writer tier) and the **S3 Management** tool in the UI. Unrelated to `POST /s3`,
which registers a catalog dataset pointing at an S3 URL and is controlled by
`CKAN_LOCAL_ENABLED`. Setup: [minio-setup.md](minio-setup.md).

#### `S3_ENDPOINT`
*Required if `S3_ENABLED=True` · default: `localhost:9000`.*
`host:port` of the S3-compatible service, reachable from inside the container,
without a scheme. **Where:** your MinIO/S3 endpoint. With the bundled Compose
service (`--profile s3`) use `minio:9000`; that service runs `pgsty/silo`, a
community fork of MinIO, published on the host as 9002 (API) and 9003
(console).

#### `S3_ACCESS_KEY` / `S3_SECRET_KEY`
*Required if `S3_ENABLED=True` · dev defaults: `minioadmin` / `minioadmin123`.*
Credentials for the S3 service. **Where:** your MinIO/S3 admin console (Access
Keys). The bundled service is started with these same two values
(`docker-compose.yml`: `${S3_ACCESS_KEY:-minioadmin}`,
`${S3_SECRET_KEY:-minioadmin123}`). The installer generates them per
installation and keeps them in `.env.install-state`; an Endpoint whose MinIO
already holds data keeps the keys it was created with.

#### `S3_SECURE`
*Optional · default: `False`.*
`True` for HTTPS, `False` for HTTP. **Where:** `True` when your S3 endpoint serves
TLS.

#### `S3_REGION`
*Optional · default: `us-east-1`.*
Region label sent to the S3 API. **Where:** match your provider; the default is
fine for MinIO.

---

## Streaming (Kafka)

#### `KAFKA_CONNECTION`
*Optional · default: `False`.*
Declares that a Kafka broker is available. It turns on the Kafka check in
`/ready` (a producer connection to the broker) and is reported in `/status/` and
the metrics report together with host and port. The API itself does not create
topics or consume messages; `POST /kafka` (controlled by `CKAN_LOCAL_ENABLED`)
only stores a dataset describing a topic.

#### `KAFKA_HOST` / `KAFKA_PORT`
*Required if `KAFKA_CONNECTION=True` · defaults: `localhost` / `9092` (an empty
value falls back to these).*
Kafka broker address as seen from inside the container. **Where:** your broker.
With the bundled Compose service (`--profile kafka`) use `kafka` and `9093`.
That broker is also published on the host as `9094` (its `9092` listener) and
`9095` (its `9093` listener), for clients outside Docker.

#### `KAFKA_PREFIX`
*Optional · default: `data_stream_`.*
Topic prefix for derived streams. The API does not apply it; it only returns
it from `GET /status/kafka-details` for clients that create streams.

#### `MAX_STREAMS`
*Optional · default: `10`.*
Per-user quota of derived streams. Like `KAFKA_PREFIX`, the API only returns
it from `GET /status/kafka-details` (`null` when unlimited); enforcing it is up
to the client that creates streams. A non-negative integer, or blank for
unlimited; a negative or non-integer value stops the API from starting.

---

## Affinities integration

#### `AFFINITIES_ENABLED`
*Optional · default: `False`.*
When `True` (and `AFFINITIES_URL` and `AFFINITIES_EP_UUID` are both set),
datasets and services created with `POST /dataset` and `POST /services` are
registered in Affinities (non-blocking — the EP keeps working if Affinities is
down). The installer always writes `False`.

#### `AFFINITIES_URL`
*Required if `AFFINITIES_ENABLED=True`.*
Base URL of the Affinities API (e.g. `http://affinities-api:8000`). **Where:** the
platform's Affinities URL, or your local one.

#### `AFFINITIES_EP_UUID`
*Required if `AFFINITIES_ENABLED=True` · default: empty.*
This Endpoint's UUID inside Affinities. Beyond the Affinities integration, the
value is used in two places even with `AFFINITIES_ENABLED=False` (not
for permissions, which Keycloak decides; see `OIDC_SERVICE_CLIENT_ID`):

- **Pelican events:** fallback client id for `GET /pelican/subscribe` when
  `PELICAN_EVENT_CLIENT_ID` is empty.
- **UI:** passed to the UI in `config.js`.

**Where:** the endpoint's `uid` in Affinities — list/create it via `GET`/`POST /ep`
on the Affinities API, or from the **Endpoints** page of the Affinities web app.
See [affinities-integration.md](affinities-integration.md). The installer does
not set it.

#### `AFFINITIES_TIMEOUT`
*Optional · default: `30`.*
HTTP timeout (seconds) for Affinities calls.

---

## Federation (metrics reporting)

#### `METRICS_ENDPOINT`
*Optional · default: `https://federation.ndp.utah.edu/metrics/`.*
The Federation endpoint this EP periodically reports health/usage metrics to,
which is how the EP becomes discoverable in the federation. Posted to only when
`IS_PUBLIC=True`. **Where:** the installer writes `<federation-url>/metrics/`
for the Federation it was pointed at; otherwise the platform's Federation
`/metrics/` URL, or your local Federation when self-hosting. Details in
[architecture/federation-and-metrics.md](architecture/federation-and-metrics.md).

#### `METRICS_INTERVAL_SECONDS`
*Optional · default: `3300` (55 min).*
How often metrics are collected (and, with `IS_PUBLIC=True`, reported). One
worker of the four does this (the leader, see
[architecture/overview.md](architecture/overview.md#9-background-work)).

#### `NETBIRD_ENABLED` / `NETBIRD_IP` / `NETBIRD_GROUP`
*Optional · defaults: empty. Read from the process environment only.*
Deployment metadata added to the metrics report so the platform can see the
Endpoint's NetBird connectivity: `netbird_enabled` (true for `1`, `true`,
`yes`, `on`), `netbird_ip` and `netbird_group`. Nothing is added when all three
are empty. The Endpoint does not use NetBird itself. **Where:** the installer
sets `NETBIRD_ENABLED=True` and `NETBIRD_IP` when it joins the machine: with
`--netbird` (since 0.34.55), and by default on a new installation (since
0.34.57; see install/README.md); otherwise whoever runs the host's NetBird
client.

#### `FEDERATION_CONFIG_ID` / `SEARCH_CKAN_URL`
*Optional · defaults: empty. Since 1.3.0.*
Catalog access for the NDP search engine, which lists this Endpoint's private
datasets for its members. With every metrics report (whatever `IS_PUBLIC`
says), the Endpoint sends its CKAN URL and `CKAN_API_KEY` to
`PUT <federation>/ep/<FEDERATION_CONFIG_ID>/catalog-access`, signed in as
`OIDC_SERVICE_CLIENT_ID` (client credentials from the AAI API's
`/client/login`). The Federation is the one `METRICS_ENDPOINT` names. Nothing
is sent while either is empty, or without `CKAN_API_KEY`,
`OIDC_SERVICE_CLIENT_ID` or `OIDC_SERVICE_CLIENT_SECRET`. A Federation older
than 2.3.0 lacks the route; that is logged once and the Endpoint keeps
working. The key is never logged.

`SEARCH_CKAN_URL` is the CKAN as the search engine reaches it, over NetBird.
**Where:** the installer writes `FEDERATION_CONFIG_ID` with `--config-id`, and
`SEARCH_CKAN_URL` as `https://<NETBIRD_IP>:<CKAN https port>` for the CKAN it
installs when the machine has a NetBird address, or from `--search-ckan-url`.
That CKAN publishes only its https port, with a self-signed certificate, so
the search engine has to skip certificate checks for it, as the Endpoint does
(`CKAN_VERIFY_SSL=False`).

> [!IMPORTANT]
> `CKAN_API_KEY` is an **admin** key of this CKAN. Once handed over, whoever
> holds the search engine's client, or reads the Federation's database, can
> change this catalog, not only read it. Leave `SEARCH_CKAN_URL` empty to hand
> nothing over.

---

## Pelican federation (external data access)

All `PELICAN_*` variables are read with `os.getenv`, so they come from the
process environment only (see [Where the values are read from](#where-the-values-are-read-from)).

#### `PELICAN_ENABLED`
*Optional · default: `False`.*
Mounts the `/pelican/*` routes: browsing/downloading from Pelican federations
(OSDF, etc.) and importing a Pelican object into a local dataset. Every route
requires at least the viewer tier; `POST /pelican/import-metadata` requires
writer.

#### `PELICAN_FEDERATION_URL`
*Optional · default: empty (uses OSDF).*
Default Pelican federation, format `pelican://host` (e.g. `pelican://osg-htc.org`).
**Where:** the federation you target; leave empty for OSDF.

#### `PELICAN_DIRECT_READS`
*Optional · default: `False`.*
Read straight from origin servers instead of caches. **Where:** keep `False` for
better performance unless you have a reason.

#### `PELICAN_MAX_READ_BYTES`
*Optional · default: `10485760` (10 MiB).*
Largest object `GET /pelican/read` returns inline. That endpoint puts the
contents in the response body, so this caps what a single request can pull into
the API's memory; a larger object is refused with 413 and must be fetched with
`/pelican/download`. A non-numeric or non-positive value falls back to the
default. **Where:** raise it only if your callers genuinely read larger objects
inline.

#### `PELICAN_EVENT_SERVER_URL`
*Optional · default: the CHTC event server.*
Event server backing `GET /pelican/subscribe`, as an `http(s)` or `ws(s)` URL.

#### `PELICAN_EVENT_CLIENT_ID`
*Optional · default: `AFFINITIES_EP_UUID`.*
Identity this Endpoint presents to the event server, used for callers that do
not bring their own. **Must be unique**: two subscribers sharing an id are
served by splitting the events between them, so each sees only a fraction. Must
not contain `/`, since it is one segment of the STOMP destination. When neither
this, the Endpoint UUID, nor a caller-supplied id is available,
`GET /pelican/subscribe` answers 503 saying so. **Where:** leave empty unless
one host runs several Endpoints.

#### `PELICAN_EVENT_USERNAME` / `PELICAN_EVENT_PASSWORD`
*Optional · default: empty. Set both or neither.*
Credentials the event server checks against its own store — unrelated to the
Endpoint token. Used for callers that do not supply their own. Temporary: they
are due to be replaced by an access token issued for NDP.

> **Callers may override all three.** `GET /pelican/subscribe` accepts
> `client_id`, `username` and `password` as query parameters, and the same
> three as the `X-Pelican-Event-Client-Id`, `X-Pelican-Event-Username` and
> `X-Pelican-Event-Password` headers, which win. Prefer the headers: a query
> string is written to the access logs of both uvicorn and nginx, so a password
> passed that way lands on disk in plain text. Credentials are taken as a pair —
> supplying only a username is refused rather than borrowing the Endpoint's
> password. Subscribers presenting the same client id share one upstream
> connection and each receive every event on it.

#### `PELICAN_EVENT_VIRTUAL_HOST`
*Optional · default: `playground`.*
STOMP virtual host sent in the CONNECT frame.

#### `PELICAN_EVENT_HEARTBEAT_MS`
*Optional · default: `10000`. Minimum 1000.*
Liveness interval. A non-numeric or too-small value falls back to the default.

---

## Remote execution (Rexec)

#### `REXEC_CONNECTION`
*Optional · default: `False`.*
Mounts `GET /status/rexec` (writer tier), which returns
`REXEC_DEPLOYMENT_API_URL` to the UI. The API does not call that service.

#### `REXEC_DEPLOYMENT_API_URL`
*Required if `REXEC_CONNECTION=True`.*
URL of the Remote Execution Deployment API. **Where:** from whoever operates that
service.

---

## Access requests

#### `ENABLE_ACCESS_REQUESTS`
*Optional · default: `False`.*
Enable the access-request workflow (a user requests access; an admin
approves/rejects). While `False` every `/user/access-requests` route answers
503. **Requires MongoDB** reachable via `MONGODB_CONNECTION_STRING` (database
`MONGODB_DATABASE`), whatever the catalog backend is. Approval calls the AAI
with the approving administrator's token and adds the user to the
Endpoint's group, `ndp_ep/<OIDC_SERVICE_CLIENT_ID>`, at the level picked: `viewer`,
`editor` (for writer) or `admin`, which is what the permission gates read;
without `OIDC_SERVICE_CLIENT_ID` or `OIDC_SERVICE_CLIENT_SECRET` it answers
503.
**Where:** turn on if you want self-service access requests; the installer
installs MongoDB for it when the catalog does not provide one.

#### `ACCESS_REQUESTS_COLLECTION`
*Optional · default: `access_requests`.*
MongoDB collection used to store access requests.

---

## New-release notice

`GET /status/version` reports the installed ep-api version and the latest
published release. The Dashboard shows admins a notice, with links to the
release notes and the CHANGELOG, when a newer release exists (since 0.34.72).

#### `RELEASE_CHECK_ENABLED`
*Optional · default: `True`.*
With `False` the Endpoint never asks for the latest release: the route answers
with `latest_version` and `update_available` set to `null`, and no notice is
shown.
**Where:** turn it off on Endpoints without internet access, or that must not
contact GitHub.

#### `RELEASE_CHECK_URL`
*Optional · default: `https://api.github.com/repos/national-data-platform/ep-api/releases/latest`.*
Where the latest release is read from. Anything that answers like the GitHub
releases API (`tag_name`, `html_url`) works.

#### `RELEASE_CHECK_INTERVAL_SECONDS`
*Optional · default: `21600` (6 hours).*
How long the latest release is kept before it is read again. A failed lookup
is retried after 15 minutes; until then the route answers with the latest
version unknown.

---

## STAC collection summaries

A dataset resource that is a STAC collection (a `collection.json`, or a
resource whose format says STAC) gets a **Collection summary** button in the
dataset view (since 0.34.77). The Endpoint reads the collection and returns,
from `GET /stac/collection`, its title, description, license, spatial and
temporal extent, summaries and items; `GET /stac/item` returns one item's
properties and download links. The browser never reads the collection itself,
so the file server needs no CORS headers.

The Endpoint only reads the URL of a resource of a public dataset in the local
or global catalog, and the items that collection links to. It reads http(s)
only, refuses loopback, link-local, multicast and reserved addresses (cloud
metadata services among them), and follows at most three redirects under the
same rules. Private network addresses are allowed, for Endpoints that keep
their files on an internal network.

#### `STAC_SUMMARY_ENABLED`
*Optional · default: `True`.*
With `False` the routes answer 404 and nothing is read.
**Where:** turn it off on Endpoints that must not make outbound requests.

#### `STAC_FETCH_TIMEOUT_SECONDS`
*Optional · default: `10`.*
How long one read of a collection or item may take.

#### `STAC_MAX_BYTES`
*Optional · default: `5000000`.*
Larger documents are not read; the route answers 502.

#### `STAC_CACHE_SECONDS`
*Optional · default: `600`.*
How long a collection or item is kept before it is read again (each API
worker keeps its own copy).

---

## Telemetry — OpenTelemetry (advanced)

Read from the process environment only: the settings class for these does not
read `.env` (see [Where the values are read from](#where-the-values-are-read-from)).

#### `OTEL_ENABLED`
*Optional · default: `False`.* Enable OpenTelemetry tracing.

#### `OTEL_SERVICE_NAME`
*Optional · default: `ep-api`.* Service name shown in traces.

#### `OTEL_EXPORTER_TYPE`
*Optional · default: `console`.* Where traces go: `console`, `otlp`, or `none`.

#### `OTEL_OTLP_ENDPOINT`
*Optional · default: `http://localhost:4317`.* OTLP collector endpoint (when
`OTEL_EXPORTER_TYPE=otlp`). **Where:** your collector's address.

#### `OTEL_OTLP_INSECURE`
*Optional · default: `True`.* Use a non-TLS OTLP connection.

---

> **Tip:** start from [`example.env`](../example.env) and override only what your
> deployment needs. When in doubt about a value for a shared platform service
> (AAI, Affinities, Federation), ask your NDP administrator.
