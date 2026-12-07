# Calls to the identity provider

Every call the Endpoint makes to the identity provider, in one list. Seven
calls in all: three are plain Keycloak (OpenID Connect and UMA), four go to
the NDP AAI API. For each one: what triggers it, what is sent, what comes
back, which fields the Endpoint reads, and how the answer becomes the
Endpoint's own status code. The last section lists, for each AAI call, the
Keycloak call that does the same job, for replacing the identity provider or
the AAI.

Both base URLs come from `KEYCLOAK_URL` (see
[configuration.md](configuration.md#keycloak_url)):

| Base | URL | Setting in code |
| ---- | --- | --------------- |
| AAI API | `<KEYCLOAK_URL>/api` | `aai_api_url` |
| Keycloak realm | `<KEYCLOAK_URL>/realms/<AUTHZ_REALM>` (`AUTHZ_REALM` defaults to `NDP`) | `keycloak_realm_url` |
| Realm token endpoint | `<realm>/protocol/openid-connect/token` | `keycloak_token_url` |

All calls are made by the Endpoint's API (Python `requests`), except the
sign-in redirect, which the browser follows. Timeouts are 10 s, and 15 s for
the AAI group calls.

## Summary

| # | Call | Kind | When | Code |
| - | ---- | ---- | ---- | ---- |
| 1 | `POST <AAI>/information` | AAI | Every request with a bearer token | [`get_current_user.py`](../api/services/auth_services/get_current_user.py) |
| 2 | `POST <token endpoint>` (UMA, `response_mode=decision`) | Keycloak | Every route that needs a tier | [`ep_access_gate.py`](../api/services/auth_services/ep_access_gate.py) |
| 3 | `POST <AAI>/user/login` | AAI | `POST /user/login` and `POST /token` (username and password) | [`user_login.py`](../api/services/auth_services/user_login.py) |
| 4 | Browser to `<realm>/protocol/openid-connect/auth` | Keycloak | "Sign in through NDP" | [`ui/src/services/oidc.js`](../ui/src/services/oidc.js) |
| 5 | `POST <token endpoint>` (`authorization_code`) | Keycloak | `POST /user/oidc/token`, after 4 | [`user_login.py`](../api/services/auth_services/user_login.py) |
| 6 | `POST <AAI>/client/login` | AAI | Approving an access request | [`aai_client.py`](../api/services/auth_services/aai_client.py) |
| 7 | `POST <AAI>/group/add-user` | AAI | Approving an access request, after 6 | [`aai_client.py`](../api/services/auth_services/aai_client.py) |

`aai_client.py` also has `list_group_members` (`GET <AAI>/group/members`),
but no route calls it; only its tests do.

`TEST_TOKEN`, when set, skips calls 1 and 2: a request carrying it is
treated as `ndp_admin` without asking the identity provider.

## 1. Who is this token? `POST <AAI>/information`

Sent on every request that carries `Authorization: Bearer <token>`.

```http
POST <KEYCLOAK_URL>/api/information
Content-Type: application/json

{"token": "<the user's access token>"}
```

**Fields the Endpoint reads from the 200 answer:**

| Field | Used for |
| ----- | -------- |
| `sub` | The user's Keycloak id: who made an access request, who owns what. Set to `"unknown"` if missing. |
| `username` (or `preferred_username`) | The name shown and stored with an access request. |
| `email` | Stored with an access request. |
| `roles`, `groups` | Shown by `GET /user/info`. Used for permissions only by the compatibility shim for clients without gates ([compatibility-shims.md](compatibility-shims.md)). |
| `clientRoles` | Shown by `GET /user/info` only. |
| `error` | If present in a 200 answer, the token is rejected. |

**Answers:**

| AAI answer | Endpoint answers |
| ---------- | ---------------- |
| 200 without `error` | Carries on with the user |
| 200 with `error` | 401 `Invalid token: <error>` |
| 400 (token cannot be decoded) | 401 `Invalid token: <error>` |
| 401, 403 | 401 |
| 500, any other status, unreachable, unreadable body | 502 |

The AAI answers 500 for a well-formed but fake JWT, so that case reaches
the user as 502, not 401.

## 2. May this user pass a gate? `POST <token endpoint>`, UMA decision

Sent on every route that needs a tier (viewer, editor, admin), after call 1.
The gates are the authorization resources `viewer-area`, `editor-area` and
`admin-area` on the Endpoint's own client (`OIDC_SERVICE_CLIENT_ID`). How
they are decided is in
[roles-and-permissions.md](roles-and-permissions.md).

```http
POST <KEYCLOAK_URL>/realms/<AUTHZ_REALM>/protocol/openid-connect/token
Authorization: Bearer <the user's access token>
Content-Type: application/x-www-form-urlencoded

grant_type=urn:ietf:params:oauth:grant-type:uma-ticket
&audience=<OIDC_SERVICE_CLIENT_ID>
&permission=<viewer-area|editor-area|admin-area>
&response_mode=decision
```

**Answers:**

| Keycloak answer | Endpoint decides |
| --------------- | ---------------- |
| 200 `{"result": true}` | Allowed |
| 403, or 200 with anything else | Not allowed: 403 |
| Body says "Client does not support permissions" | Client from Federation 1.x: decides from `roles` and `groups` of call 1 (compatibility shim) |
| 401 | 401 `Invalid or expired token` |
| 5xx, unreachable | 502 |

This is standard Keycloak Authorization Services; no AAI involved.

## 3. Username and password sign-in, `POST <AAI>/user/login`

Sent by `POST /user/login` (JSON) and its alias `POST /token` (form), for
users who sign in with a password instead of the identity provider's page.

```http
POST <KEYCLOAK_URL>/api/user/login
Content-Type: application/json

{"username": "<username>", "password": "<password>"}
```

**Answer read:** a 200 JSON object with `access_token` (required); the
Endpoint returns the whole object to the caller, which typically also has
`token_type`, `roles` and `groups`.

| AAI answer | Endpoint answers |
| ---------- | ---------------- |
| 200 with `access_token` | 200, the AAI's object |
| 200 without `access_token`, or not JSON | 502 |
| 400, 401, 403 | 401, with the AAI's `error` or `detail` when given |
| Anything else, unreachable | 502 |

## 4. Sign-in page, browser to `<realm>/protocol/openid-connect/auth`

"Sign in through NDP" in the UI (only with `OIDC_ENABLED=True`) sends the
browser to Keycloak's authorization endpoint, as a standard OpenID Connect
authorization-code request: `client_id=<OIDC_SERVICE_CLIENT_ID>`,
`redirect_uri=<OIDC_REDIRECT_URI>`, `response_type=code`,
`scope` from `OIDC_SCOPE` (default `openid profile email`), a
`state`, `prompt=login` after a sign-out, and, over https only, PKCE (`code_challenge`,
`code_challenge_method=S256`). Keycloak sends the browser back to
`OIDC_REDIRECT_URI` with `code` and `state`.

The Endpoint's API makes no call here. Which login methods the page offers
(CILogon, Globus, "Staff") is the realm's configuration.

## 5. Redeem the sign-in code, `POST <token endpoint>`, `authorization_code`

Sent by `POST /user/oidc/token`, which the UI calls with the `code` from
call 4 (and the PKCE verifier, when there is one). The client is
confidential, so the code is redeemed by the API, which holds the secret.

```http
POST <KEYCLOAK_URL>/realms/<AUTHZ_REALM>/protocol/openid-connect/token
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code
&code=<code>
&redirect_uri=<OIDC_REDIRECT_URI>
&client_id=<OIDC_SERVICE_CLIENT_ID>
&client_secret=<OIDC_SERVICE_CLIENT_SECRET>
[&code_verifier=<verifier>]
```

**Answer read:** `access_token`, `token_type` and `expires_in`. Only these go
back to the browser; the refresh token is dropped.

| Keycloak answer | Endpoint answers |
| --------------- | ---------------- |
| 200 with `access_token` | 200 `{access_token, token_type, expires_in}` |
| `error` = `invalid_client` or `unauthorized_client` | 503, naming the client settings to check |
| Other 400, 401 (expired or reused code, wrong verifier) | 400 "Please sign in again" |
| Anything else, unreachable | 502 |
| Sign-in not set up (`OIDC_ENABLED`, redirect URI, client id or secret missing) | 503, without calling Keycloak |

## 6. The Endpoint's own token, `POST <AAI>/client/login`

Sent when an admin approves an access request, to prove to the AAI (call 7)
which app is calling. Skipped when `OIDC_SERVICE_CLIENT_SECRET` is empty
(Endpoints installed before the service client; compatibility shim).

```http
POST <KEYCLOAK_URL>/api/client/login
Content-Type: application/json

{"client_id": "<OIDC_SERVICE_CLIENT_ID>", "secret": "<OIDC_SERVICE_CLIENT_SECRET>"}
```

**Answer read:** `access_token` from a 200 answer.

| AAI answer | Endpoint answers |
| ---------- | ---------------- |
| 200 with `access_token` | Uses it in call 7 |
| 400, 401 | 503, naming `OIDC_SERVICE_CLIENT_ID` and `OIDC_SERVICE_CLIENT_SECRET` |
| Anything else, unreachable | 502 |

## 7. Grant access, `POST <AAI>/group/add-user`

Sent when an admin approves an access request, after call 6.

```http
POST <KEYCLOAK_URL>/api/group/add-user
Authorization: Bearer <the approving admin's access token>
X-Client-Assertion: Bearer <token from call 6>
Content-Type: application/json

{"groupName": "ndp_ep/<OIDC_SERVICE_CLIENT_ID>",
 "user": "<requester's sub>",
 "role": "viewer|editor|admin"}
```

`X-Client-Assertion` is left out when call 6 was skipped. The requested
tier `writer` is sent as `editor`. The AAI adds the user to the group,
assigns the realm role `group:<group>:<role>` and puts the user in the
level's subgroup (`<group>/viewers`, `/editors`, `/admins`), which the gates
of call 2 are decided on. It accepts the admin's token only when its holder
is in the group's `admins` subgroup (or an ancestor's) or holds `ndp_admin`.
Details in
[roles-and-permissions.md](roles-and-permissions.md#4-aai-api-for-group-management).

**Answer read:** none beyond the status; a JSON body is returned to the
caller as is.

| AAI answer | Endpoint answers |
| ---------- | ---------------- |
| 2xx other than 207 | Approved |
| 207 (some users not added) | 502 |
| 400, 401 | 502 (the admin's token was already accepted; this is a configuration problem) |
| 403 | 403, with the AAI's reason |
| 404 | 404, with the AAI's reason |
| Anything else, unreachable | 502 |

## Replacing the AAI calls with Keycloak

Calls 2, 4 and 5 are plain Keycloak and work against any Keycloak realm.
The AAI calls are thin layers over Keycloak; the standard Keycloak call
that does the same job for each:

| AAI call | Keycloak equivalent | What changes |
| -------- | ------------------- | ------------ |
| 1. `/information` | `GET <realm>/protocol/openid-connect/userinfo` with the user's bearer token | Returns `sub`, `preferred_username` and `email` by default. `roles` and `groups` only with protocol mappers on the client scope; the Endpoint needs them only for the compatibility shim. A rejected token is a 401. |
| 3. `/user/login` | `POST <token endpoint>` with `grant_type=password`, `client_id`, `username`, `password` | Needs a client with "Direct access grants" enabled. The answer has `access_token` but no `roles`/`groups`. |
| 6. `/client/login` | `POST <token endpoint>` with `grant_type=client_credentials`, `client_id`, `client_secret` | Same token; the Endpoint's client needs "Service accounts" enabled. |
| 7. `/group/add-user` | Keycloak Admin REST API: `PUT /admin/realms/<realm>/users/<user id>/groups/<group id>` for the level's subgroup, and `POST /admin/realms/<realm>/users/<user id>/role-mappings/realm` for the realm role | The admin REST API needs a caller with realm-management rights, and it does not check that the approving admin is an admin of that group, nor which app is calling. The AAI exists to make those two checks; replacing it means doing them somewhere else. |
