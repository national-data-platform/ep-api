# Installing an Endpoint

```bash
git clone https://github.com/national-data-platform/ep-api.git
cd ep-api
./install/install.sh --config-id <your-federation-config-id>
```

or, without a checkout (the script clones the latest release of the repository
into `~/ndp-ep` and runs from there):

```bash
bash <(curl -fsSL https://raw.githubusercontent.com/national-data-platform/ep-api/main/install/install.sh) [options]
```

From the web it installs the newest release tag (`vX.Y.Z`; pre-releases are
skipped) and prints which, so the same command installs the same program until
a new version is released. `--ref <tag|branch>` installs another one — a tag to
pin a version, `main` for the development version — and so does `EP_REPO_REF`,
which the platform's `setup.sh` sets; the flag wins over it. `EP_INSTALL_DIR`
and `EP_REPO_URL` override the location and the repository. The version that
ran is recorded as `INSTALLER_VERSION` in `.env.install-state` and in the
[install log](#the-install-log).

### Verified, pinned to a release

Each release (since 0.34.64) carries the installer and its checksum as assets:
`install.sh` and `SHA256SUMS`. Downloaded from a release, the installer installs
that release, and it can be checked before it runs:

```bash
V=v1.2.0   # the release to install
curl -fsSLO "https://github.com/national-data-platform/ep-api/releases/download/$V/install.sh"
curl -fsSLO "https://github.com/national-data-platform/ep-api/releases/download/$V/SHA256SUMS"
sha256sum -c SHA256SUMS && bash install.sh [options]
```

The checksum protects against a corrupted or altered download, not against a
compromised GitHub account; the assets are not signed yet. The asset is
`install/install.sh` of that tag with one line set (`INSTALLER_RELEASE`, built
by `scripts/build_installer_asset.py`). The checksum of the installer that ran
is recorded as `INSTALLER_SHA256` in `.env.install-state`.

The installer needs `curl`, `python3`, `docker` and Docker Compose (`git` too
when it has to clone). It renders `.env` from `example.env`, builds the image
from the checkout and starts it with `docker compose up -d --build`, then waits
for `/health` and prints the UI address.

The configuration id comes from registering the Endpoint with the NDP
Federation. A walk-through for operators is in
[docs/installing-with-the-script.md](../docs/installing-with-the-script.md).

## Registering

Without a configuration id, an interactive run offers to register the Endpoint.
Registration (`POST /ep/simple` on the Federation) creates this Endpoint's
**Keycloak client and group**, whose permission gates decide who may read, write and administer it. It also fetches a staging-catalog token and registers the Endpoint in
Affinities.

It needs your NDP access token, from your user panel on the platform. The user
id the Federation records as the group's administrator is read from that
token, so it always matches whoever registered.

Registration happens **before** anything is installed: the configuration it
returns then drives the rest of the install, exactly as an id passed on the
command line would. Keep the id it prints — `--config-id <id>` reproduces the
same Endpoint without registering again.

The Federation defaults to production (`https://federation.ndp.utah.edu`),
where registering creates a real Keycloak client; the installer says so before
asking. `--env test` selects `https://test.federation.ndp.utah.edu`, and
`--federation-url` any other. The URL in use is printed at the start of every
run.

The Endpoint checks tokens with the identity provider of the same platform.
`KEYCLOAK_URL` (its host) is, first to last: `--auth-api-url`; the remembered
one, or the one typed at the prompt; the `auth_api_url` the Federation returns
with the configuration (sci-ndp/ndp-federation#134); the test identity
provider (`https://idp-test.nationaldataplatform.org`) with `--env test` or the
test Federation's URL; production otherwise. Only the host is kept, so an old
`…/temp/information` URL works too. At the prompt, Enter on the offered
fallback lets the Federation's identity provider apply.

From the registration the installer sets:

| Registration field | `.env` |
|---|---|
| organization, endpoint name | `ORGANIZATION`, `EP_NAME` |
| Keycloak client and realm | `OIDC_SERVICE_CLIENT_ID=ep-<config-id>`, `AUTHZ_REALM` (only when the client is this Endpoint's own) |
| streaming | `KAFKA_CONNECTION=True` and the `kafka` compose profile |
| JupyterHub | `USE_JUPYTERLAB=True`, `JUPYTER_URL` |
| staging catalog URL and key | `PRE_CKAN_ENABLED=True`, `PRE_CKAN_URL`, `PRE_CKAN_API_KEY`, `PRE_CKAN_ORGANIZATION=ep-<config-id>` |
| listed on the platform | `IS_PUBLIC` |

A remote-execution URL given while registering sets `REXEC_CONNECTION=True`
and `REXEC_DEPLOYMENT_API_URL`; the Federation does not store it, so it is
applied only in the run that registers. Whatever the Federation,
`METRICS_ENDPOINT` is set to `<federation-url>/metrics/`. Without a
registration `IS_PUBLIC` is `False`, so no metrics are posted.

## Installing interactively

Run it with no arguments on a terminal and it asks, in this order (each
question is preceded by a short explanation, omitted here):

```
  Configuration id (blank to skip):

  Which local catalog should this Endpoint use?
    1) None — nothing is stored locally (quickest)
    2) MongoDB, installed alongside the Endpoint
    3) MongoDB, one I already have
    4) CKAN, installed by this script (takes several minutes)
    5) CKAN, one I already have
  Choice [1]:

  Enable S3 object storage? [y/N]:

  Register this Endpoint with the Federation now? [Y/n]:
    yes → Your NDP access token (not shown):
          Organization name [My-Organization]:
          Endpoint name [my_endpoint]:
          Contact email:
          List this Endpoint on the platform? [Y/n]:
          Enable JupyterHub? [y/N]:
          Enable data streaming (Kafka)? [y/N]:
          Enable remote execution? [y/N]:
          Continue? [Y/n]:
    no  → Organization name [My-Organization]:
          Endpoint name [my_endpoint]:

  Port to publish the Endpoint on [8002]:
  Identity provider URL [https://idp.nationaldataplatform.org]:
  Enable access requests? [y/N]:
```

- With a configuration id (typed, or passed with `--config-id`), the
  registration question is skipped and the installer first offers to use
  remembered settings (below).
- Federation 2.0.0 gives a configuration only to an admin of that Endpoint,
  from your NDP access token; older Federations give it without one. The
  installer asks for the token (hidden) only when the Federation turns the
  request down, and asks once: the same token serves the remembered settings
  and the NetBird key. With `--login-client-id` it opens a sign-in instead
  (a link and a code to enter there). Without prompts, pass
  `--ndp-token-file <path>`.
- Catalog choices 3 and 5 ask for the existing MongoDB connection string, or
  the CKAN URL, API key and the username the key belongs to. Choice 4 asks,
  after the port, for CKAN's https, http and application ports. Its admin
  username and password are asked when registering (and sent to the
  Federation); with `--config-id` they come from the configuration, and a
  standalone Endpoint is asked only for the username.
- Answering yes to S3 asks whether to install MinIO or use an S3-compatible
  service you already run (endpoint, keys, region, https).
- The suggested Endpoint port is the first free one from 8002 (or from
  `--ep-api-port`); the CKAN ports likewise from 8443, 81 and 5000.

Enter accepts the value in brackets. Nothing is written or started until the
answers are given; before installing CKAN there is one more confirmation.

### Without prompts

Prompts are skipped entirely when there is no terminal (CI, the sandbox) or
when `--yes` is given. Every answer then comes from a flag or its default, and
no registration is attempted, so an unattended install that should belong to
the Federation needs `--config-id`.

With `--config-id` and the owner's token in `--ndp-token-file`, an unattended
run reads the [remembered settings](#remembered-settings) too, and says so
(`Loaded the settings remembered for this Endpoint`). It only reads them; and
options on the command line still win. A remembered existing CKAN or S3 still
needs its key on the command line, since keys are never remembered.
`--no-remembered-settings` skips them.

An existing `.env` is always copied to `.env.backup.<timestamp>` first.
Without `--yes` or `--overwrite-env`, the installer then asks before
overwriting it.

## Access requests

The self-service workflow: someone without access asks for it from the login
screen, and an administrator approves or rejects it from the UI. Requests are
stored in MongoDB, read through `MONGODB_CONNECTION_STRING`, whatever the
catalog is — so answering yes (or `--access-requests`) also starts the bundled
MongoDB unless the catalog already provides one, and points the Endpoint at it.
Approval grants membership of the group the Federation created with the
Endpoint's client, `ndp_ep/<OIDC_SERVICE_CLIENT_ID>`.

The `mongo-express` administration console in the compose file has its own
profile and is never started by the installer — it exposes the whole database
with the same demo credentials in every deployment. Bring it up deliberately if
you want it:

```bash
docker compose --profile mongodb --profile mongo-express up -d
```

[docs/sequence-diagrams/installing-standalone-no-catalog.md](../docs/sequence-diagrams/installing-standalone-no-catalog.md)
follows a standalone run end to end — every prompt, who is contacted, what is
started, and the `.env` it produces.

## Remembered settings

A Federation registration does not record the catalog, object storage, access
requests, the port or the AAI URL. With a configuration id, the installer
offers to keep those answers in the Federation under that same id
(`/ep/<id>/settings`), so installing the Endpoint again — here or on another
machine — reuses them. Accepting asks for your NDP access token; declining
asks for nothing and sends nothing.

Only answers travel. Credentials — the CKAN and S3 keys, the token itself — are
not remembered; `install/remembered_settings.py` lists what is.

Options given on the command line win over remembered answers: with a
remembered `backend=none`, `--backend ckan` installs CKAN, and `--ep-api-port`
is offered as given. A remembered catalog URL is only reused with the backend
it belongs to. `--dry-run` reads the remembered settings but never writes them.

If the Federation cannot be reached, or does not offer remembered settings,
the installer says so and carries on.

## NetBird and Affinities

Both need a Federation registration (`--config-id`) on Federation 1.12.9 or
later, which serves the URLs with the configuration (since 0.34.55). Once
turned on, a re-run of the installer in the same checkout keeps them without
the flags.

A **new installation joins NetBird by default** (since 0.34.57): without
`--netbird` the installer tries to join and, when it cannot (no management
URL or setup key from the Federation, `sudo` that would need a password nobody
can type, or no terminal to ask in), says why and how to join later and
carries on without it; the next run tries again. `--no-netbird` turns it off,
and is remembered. With `--netbird` it stops instead when it cannot join. An
Endpoint installed before 0.34.57 keeps what it had when the installer is
re-run to upgrade it: it only joins with `--netbird`.

**Affinities is on when the configuration holds its id** (since 0.34.81): a
configuration with both the Affinities URL and this Endpoint's Affinities id
means the Endpoint is already registered there. `--no-affinities` turns it
off, and is remembered; without the id it stays off.

- **`--netbird`** joins the machine to NDP's NetBird network, whose
  management URL the Federation gives (`netbird_management_url`;
  `--netbird-management-url` overrides it). The NetBird client is the native
  one on the host, as on the machines already in the network: if `netbird` is
  missing, the installer downloads the NetBird release pinned in
  `install/netbird.sha256` (0.85.1, linux amd64/arm64) from GitHub, installs it
  only if its SHA-256 matches the pinned one, and installs and starts its
  service (`sudo`); a mismatch is reported and nothing is installed. To move
  to a newer client, replace both lines of that file with the new release's
  checksums. A re-run of the installer updates a connected client that is
  older than the pinned release, with `apt-get install netbird=<version>` where
  the NetBird apt repository offers it and from the verified release
  otherwise, and waits up to 60 s (`EP_NETBIRD_RECONNECT_SECONDS`) for it to
  reconnect; if it does not, the previous client is put back. A client that is
  newer than the pin, or a run without passwordless `sudo` and nobody to type
  the password, is left as it is. Between runs, a systemd timer
  (`ndp-netbird-update.timer`, twice a month at a random time) does the same
  with the pin on ep-api's main branch, so a pin raised there (the weekly
  netbird-pin workflow proposes one when NetBird releases) reaches every
  connected Endpoint without anyone re-running the installer. It runs
  `/usr/local/lib/ndp-ep/netbird-update.sh`, a root-owned copy of
  `install/netbird-update.sh`; `sudo systemctl start ndp-netbird-update.service`
  runs it now, and `--no-netbird-updates` removes it. If the machine is
  not connected yet, it runs `netbird up --management-url <url>
  --setup-key-file <file>` (`sudo`; for an account that is not in
  `/etc/passwd`, such as an LDAP/SSSD directory account, without the sudo user
  variables, which NetBird cannot resolve for such accounts). The key comes
  from the Federation (1.12.10
  or later), which hands it only to the owner of the configuration: the
  installer asks for your NDP access token (hidden; `--ndp-token-file <path>`
  for unattended runs) and fetches it, so you never need to know the key
  (since 0.34.56). `--netbird-setup-key-file <path>`, or a hidden prompt when
  the Federation cannot give it, are the alternatives. Neither the token nor
  the key is written to `.env`, the install state or the output; once
  connected the key is not needed again. Groups are assigned by the NetBird server's policy.
  The installer then writes `NETBIRD_ENABLED=True` and the machine's NetBird
  address (`NETBIRD_IP`) to `.env`, for the metrics report. The Endpoint's own
  domain and port do not change.
- **`--affinities`** turns the Affinities integration on with the Affinities
  URL the Federation gives (`affinities_url`) and the id Affinities gave this
  Endpoint when it registered (`affinities_uid`): `AFFINITIES_ENABLED=True`,
  `AFFINITIES_URL`, `AFFINITIES_EP_UUID`. The installer stops if the
  configuration lacks either. Without the flag, the same happens whenever the
  configuration has both, except that nothing stops when it does not.

## Options

`./install/install.sh --help` prints the same list.

| Option | |
|---|---|
| `--config-id <id>` | Federation configuration id (`--config_id` is accepted too) |
| `--federation-url <url>` | default `https://federation.ndp.utah.edu` (`--federation_url` is accepted too) |
| `--env prod\|test` | pick the Federation by name; ignored when `--federation-url` is given, except that `test` still picks the test identity provider |
| `--auth-api-url <url>` | identity provider the Endpoint checks tokens with (only its host is kept); see above for the default |
| `--backend none\|mongodb\|ckan` | local catalog backend, default `none` |
| `--mongodb-url <url>` | use this existing MongoDB instead of starting one |
| `--ep-api-port <port>` | host port for the Endpoint, default `8002` |
| `--instance <name>` | run this Endpoint next to others on the same host (see [docs/operations.md](../docs/operations.md#several-endpoints-on-one-host)); default `ndp`, a single Endpoint |
| `--access-requests` | enable the access-request workflow |
| `--s3` | enable S3 storage with the bundled MinIO (compose profile `s3`) |
| `--s3-endpoint <host>` | use this existing S3-compatible service instead (implies `--s3`) |
| `--s3-access-key`, `--s3-secret-key` | its credentials, required with `--s3-endpoint` |
| `--s3-region <region>` | default `us-east-1` |
| `--s3-secure` | reach that S3 over https |
| `--ckan-*` | see [CKAN](#ckan) |
| `--dry-run` | render the configuration and run the checks, start nothing |
| `--netbird` | join NDP's NetBird network, and stop if it cannot (see [NetBird and Affinities](#netbird-and-affinities)); a new installation joins without it |
| `--no-netbird` | do not join NetBird; remembered |
| `--no-netbird-updates` | do not set up the timer that keeps the NetBird client on the release NDP supports (`--netbird-updates` turns it back on); remembered |
| `--ndp-sign-in` / `--no-ndp-sign-in` | offer "Sign in through NDP" on the login screen with the Endpoint's own client (needs a registration); asked when interactive; remembered |
| `--ndp-sign-in-redirect-uri <url>` | the login callback URL as users' browsers reach it (implies `--ndp-sign-in`); default `http://<host-ip>:<ep-api-port>/ui/auth/callback` |
| `--netbird-setup-key-file <path>` | file with the NetBird setup key; implies `--netbird` |
| `--netbird-management-url <url>` | override the management URL the Federation gives |
| `--ndp-token-file <path>` | file with your NDP access token, for runs without prompts: used to read the configuration from a Federation that requires it, for the remembered settings, and so `--netbird` fetches the key from the Federation |
| `--login-client-id <id>` | get the token by signing in through the browser (OAuth device flow) instead of pasting it; needs a public client of the identity provider with the device flow enabled. Default `$NDP_LOGIN_CLIENT_ID`, else off |
| `--login-issuer <url>` | the realm to sign in to; default `$NDP_LOGIN_ISSUER`, else `https://idp.nationaldataplatform.org/realms/NDP` |
| `--affinities` | turn the Affinities integration on from the Federation configuration, and stop if it lacks the URL or id; the default when it has both |
| `--no-affinities` | keep the Affinities integration off; remembered |
| `--ckan-global-url <url>` | the platform's global catalog the Endpoint searches (`CKAN_GLOBAL_URL`); default the production catalog; kept on re-runs and remembered |
| `--bind <address>` | publish every port (the Endpoint's, the bundled services' and the bundled CKAN's) on this IP address only, e.g. `127.0.0.1` behind a reverse proxy or tunnel; see [Publishing on one address](#publishing-on-one-address); kept on re-runs, `--bind all` undoes it |
| `--no-remembered-settings` | do not read the answers the Federation remembers for this Endpoint |
| `--no-start` | write everything, bring nothing up; prints the command to start it |
| `--yes` | no prompts at all (see [Without prompts](#without-prompts)), and overwrite an existing `.env` without asking |
| `--overwrite-env` | overwrite an existing `.env` without asking, but still ask everything else |
| `--ref <tag\|branch>` | from the web: install this version instead of the latest release (`main` for the development version) |
| `--log-file <path>` | append the run to `<path>` instead of `install.log` in the checkout; `/dev/null` keeps no log (see [The install log](#the-install-log)) |
| `--compose-timeout <n>` | give up when building and starting a stack takes more than `<n>` minutes (`<n>s` for seconds); default `30`, `0` for no limit |
| `-h`, `--help` | usage |

The underscore spellings are the ones the platform's create-endpoint page
sends; the hyphenated ones are the documented spellings.

`--dry-run` is the quickest way to see what a registration would produce. It
never installs anything, including CKAN, and writes nothing to the Federation.

Re-running the installer in a checkout that already has a `.env` is how an
Endpoint is upgraded or reconfigured. The installer asks once, before doing any
work, whether to replace it: Enter means yes, and the current file is always
kept as `.env.backup.<date>`. Answering no stops the run with nothing changed.
On a re-run, the port the Endpoint's own container holds is offered again
rather than the next free one.

### No local catalog

The default, and the quickest Endpoint to stand up:

```bash
./install/install.sh --backend none
```

Nothing is installed and nothing is stored here. The Endpoint authenticates
users, searches the platform's global catalog, serves its UI and reports to
the Federation. It renders `LOCAL_CATALOG_BACKEND=none` and
`CKAN_LOCAL_ENABLED=False`, which leaves the routes that write to a local
catalog unmounted — nothing can be published, including to the staging
catalog. Re-running the installer with `--backend mongodb` or `--backend ckan`
adds a catalog later.

`/ready` reports the local catalog as `disabled` rather than down, so an
Endpoint with no catalog is healthy rather than perpetually 503.

### MongoDB

The installer starts the bundled MongoDB (compose profile `mongodb`) and sets
`MONGODB_CONNECTION_STRING=mongodb://admin:admin123@mongodb:27017`, unless you
point at one you already run:

```bash
./install/install.sh --backend mongodb --mongodb-url mongodb://your-host:27017
```

With `--mongodb-url` the bundled MongoDB is not started. The connection string
must be reachable from inside the Endpoint container — a MongoDB on the host is
`mongodb://host.docker.internal:27017`.

### CKAN

```bash
./install/install.sh --config-id <id> --backend ckan
```

installs CKAN, waits for it to come up, creates a sysadmin and mints an API
token for the Endpoint to use. The sysadmin is the CKAN admin of the
Federation configuration (`ckan_name`, `ckan_password`), when it has one.

> [!IMPORTANT]
> **The CKAN admin password is stored in the NDP Federation**, with the
> Endpoint's configuration, so it can be recovered later. **Do not use a
> password you use for anything else.** Leave it blank and the installer
> generates one.
 CKAN is a separate project with its own compose
stack, so it is cloned **next to** this repository (`../ndp-ckan` by default),
not into it.

| Option | |
|---|---|
| `--ckan-url`, `--ckan-api-key` | use a CKAN that already exists instead of installing one |
| `--search-ckan-url <url>` | this CKAN as the NDP search engine reaches it over NetBird; default `https://<NetBird IP>:<ckan-ssl-port>` (self-signed certificate) for the CKAN the script installs, none for `--ckan-url` |
| `--ckan-dir <path>` | where to install it, default `../ndp-ckan` |
| `--ckan-repo <url>` | default `https://github.com/sci-ndp/pop-ckan-docker.git` |
| `--ckan-sysadmin <name>` | account to create; default the configuration's, else `ckan_admin` |
| `--ckan-password <pass>` | its password; default the configuration's (when it has the 8 characters CKAN needs), else generated |
| `--ckan-site-url <url>` | how the Endpoint reaches CKAN, default `https://<host-ip>:<ckan-ssl-port>`; `<host-ip>` is the source address of the default route, or the host network's own address when that route goes through a VPN (#456) |
| `--ckan-ssl-port <port>` | CKAN's https port on the host, default `8443` |
| `--ckan-http-port <port>` | CKAN's http port on the host, default `81` |
| `--ckan-app-port <port>` | CKAN's application port on the host, default `5000` |

> [!IMPORTANT]
> **The CKAN API key is handed to the NDP Federation for the search engine**
> (since 1.3.0), so it can list this Endpoint's private datasets for its
> members. It is an admin key of this CKAN: whoever holds the search engine's
> client can change the catalog. The installer writes `FEDERATION_CONFIG_ID`
> and `SEARCH_CKAN_URL`; leave `SEARCH_CKAN_URL` empty in `.env` to hand
> nothing over. See docs/configuration.md.

The minted token, the CKAN URL and the sysadmin credentials are written to
`.env.install-state` (mode 600, ignored by git). Re-running the installer
reuses them instead of minting another token, so it is safe to run repeatedly.

An installed CKAN is served over https with a self-signed certificate, so the
installer sets `CKAN_VERIFY_SSL=False` and uses `curl -k` for its checks.

Reachability and the key are checked separately, so an unreachable CKAN is not
reported as a bad key. The key is checked with `api_token_list`, which answers
403 without a valid token — most CKAN read actions answer 200 to anonymous
callers, so checking against one of those would pass with any string at all
and prove nothing. Checking the key needs a username, so with `--ckan-url`
pass `--ckan-sysadmin <name>` to enable it; without it the installer says the
key went unverified rather than implying it passed.

## Publishing on one address

By default Docker publishes every port on all interfaces, IPv4 and IPv6. With
`--bind 127.0.0.1` (or any IP address) the installer writes a
`docker-compose.override.yml` next to the Endpoint's `docker-compose.yml`, and
next to the bundled CKAN's, publishing each of their ports on that address
only. Compose reads that file by itself, so `install.sh start`, `stop` and a
plain `docker compose up` keep it. The ports are read from the Compose files
(`install/bind_ports.py`), so nothing has to be kept in step by hand.

- It needs Docker Compose 2.24 or later (for `!override`).
- The address is kept in the install state; `--bind all` removes the files and
  goes back to every interface.
- A `docker-compose.override.yml` the installer did not write is never
  replaced or removed: `--bind` stops and says so.

## Credentials of services that are not installed

`MONGODB_CONNECTION_STRING`, `MONGODB_ROOT_PASSWORD`, `S3_ACCESS_KEY` and
`S3_SECRET_KEY` are left empty when the installer installs no MongoDB or MinIO
and none is given, rather than carrying `example.env`'s demo values (since
0.34.81). A later run that turns one on generates its own.

## Managing an installed Endpoint

The same script reports on, stops, starts and removes the Endpoint a checkout
holds — from the checkout (`./install/install.sh <command>`) or from the web
(`bash <(curl …/install.sh) <command>`, which acts on `~/ndp-ep`, or
`~/ndp-ep-<name>` with `--instance <name>`, or `EP_INSTALL_DIR`, without
fetching anything). It finds the containers, volumes and networks by their
Compose project label, so no port or profile has to be remembered.

| Command | |
|---|---|
| `status` | instance, Compose project, installer version, catalog, containers running, port, `/health`, NetBird connection, the CKAN set up for it; changes nothing and writes no log |
| `stop` | stops the Endpoint's containers, and the CKAN the installer set up for it |
| `start` | starts them again as they were created, on the same ports (unlike a bare `docker compose up`, which publishes the default port, #370) |
| `uninstall` | removes the containers and networks, the CKAN containers the installer created, and the `.env.backup.*` files, which hold old credentials; asks first (`--yes` where nobody can answer) |
| `uninstall --remove-data` | also deletes the data volumes (and the CKAN's), `.env` and `.env.install-state` |

Without `--remove-data` the data, `.env` and the install state stay, so running
the installer again brings the same Endpoint back with its data: the state
holds the generated MongoDB and MinIO credentials that data opens with. The
checkout itself is never deleted, and the machine stays in NetBird (other
Endpoints on it may use it); `uninstall` says how to leave.

The install records the port (`EP_API_PORT`) and the CKAN folder it created
(`CKAN_DIR`, `CKAN_CREATED`) in `.env.install-state` since 0.34.63; for an
Endpoint installed earlier the port is read from its running container and the
CKAN folder is the installer's default.

## The install log

Every run is appended to `install.log` in the checkout (`~/ndp-ep` or
`~/ndp-ep-<instance>` when installed from the web), readable by its owner only.
Each run starts with a header — time, installer version (`git describe`),
arguments, user and host, Federation — followed by everything the run printed,
without colour codes. The values of `--ckan-password`, `--ckan-api-key`,
`--s3-access-key` and `--s3-secret-key` are masked in the header; prompts that
hide what is typed keep hiding it. Re-runs append, so a failed attempt and the
retry are both there, and a failure ends with the path of the log. A log that
cannot be written is reported and the install carries on.

## Time limit on building and starting

`docker compose up -d --build`, for the Endpoint and for the CKAN the installer
sets up, runs under a time limit: 30 minutes unless `--compose-timeout` says
otherwise. While it runs, a line every minute says it is still working, so a
slow first build is not mistaken for a hang. A pull stalled on a registry, a
Docker Hub rate limit or a proxy then stops the run with what to check instead
of waiting for ever; running the installer again carries on from there. Without
the `timeout` command (coreutils) there is no limit, and the installer says so.

## How it works

**It never edits files in this repository.** The published port is set with
`EP_API_PORT`, which `docker-compose.yml` reads (`"${EP_API_PORT:-8002}:80"`)
and the installer also writes to `.env`, so a plain `docker compose up` keeps
it; optional services are chosen with compose profiles.

**It has no list of settings of its own.** `.env` is rendered from
`example.env` by `install/render_env.py`, which keeps every comment and
documented default and fails if the installer sets a variable `example.env`
does not document (`install/tests/test_render_env.py` checks this too). A
variable added to `example.env` reaches new installations without this
directory changing.

Optional integrations — Kafka, S3, JupyterLab, Pelican, affinities, remote
execution, the staging catalog, identity-provider sign-in — and `IS_PUBLIC`
are switched **off** unless the answers or the registration provide them.
`example.env` is written as a demo with them on, which is right for a reference
file and wrong for a fresh install.

## Testing changes

Unit tests, run by CI along with the rest of the suite:

```bash
pytest install/tests/
```

To exercise the installer itself, a sandbox runs it inside a throwaway
Docker-in-Docker container, so every run starts from a clean machine and the
host's Docker state is untouched:

```bash
./install/tests/sandbox.sh                                   # render only
./install/tests/sandbox.sh -- --backend mongodb --yes        # full install
./install/tests/sandbox.sh -- --config-id <id> --dry-run --yes
./install/tests/sandbox.sh --keep -- --backend mongodb --yes # leave it up
./install/tests/sandbox.sh --shell                           # look around
```

The sandbox copies the working tree, not a git export, so uncommitted changes
are what gets tested.

## Not done

- **JupyterHub is not provisioned.** A registration that asks for it sets
  `USE_JUPYTERLAB` and `JUPYTER_URL` so the UI links to it; no JupyterHub is
  started.
- **"Sign in through NDP" is on only when asked** (issue #219). With a
  registration, the installer saves the client it creates as the Endpoint's
  service client (`OIDC_SERVICE_CLIENT_ID`, whose gates decide permissions, and
  `OIDC_SERVICE_CLIENT_SECRET`, never printed). Users can sign in with that
  client: an interactive run asks whether to offer the button (yes by default)
  and the callback URL users' browsers reach,
  `http://<host-ip>:<ep-api-port>/ui/auth/callback` by default; an unattended
  run turns it on with `--ndp-sign-in` or `--ndp-sign-in-redirect-uri <url>`.
  The choice and the URL are remembered, and an Endpoint that set
  `OIDC_ENABLED=True` by hand keeps it. Behind a proxy or a `ROOT_PATH`, give
  the URL users really reach. Its tokens must carry the `sub` claim, which the
  AAI API looks the user up by. See
  [docs/configuration.md](../docs/configuration.md).
- **The JupyterHub and Kafka installs of the old NDP-EP `setup.sh` are not
  done.** That script started a JupyterHub (sci-ndp/jhub) with Keycloak login,
  using the registration's client secret, and a Kafka broker. Neither came
  over when NDP-EP switched to this installer (2026-10-02).
