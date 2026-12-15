# CDX GLORY — API v1 Documentation

External REST API for the **CDX BR RANK GLORY** system. Everything the website dashboard and the admin panel can do is available under `/api/v1/*`, authenticated with an **API key** created from the Admin Panel (`Admin Panel → API Keys`).

> Base URL: `https://<your-deployed-app-domain>` (e.g. your Railway URL)
> All endpoints return JSON. `Content-Type: application/json` for POST bodies.

---

## 1. Authentication

Every protected endpoint needs your API key in a header:

```
X-API-Key: cdx_sk_xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
```

(Alternative: append `?api_key=cdx_sk_...` to the URL — but the header is recommended so the key doesn't end up in server/browser logs.)

Keys are created by the **admin** inside the Admin Panel (`API Keys` section) and handed to the user. A key:

- belongs to one user account ("owner") and acts **as that user**;
- can be **revoked, regenerated (new secret), expired, or locked to specific website origins (CORS)** at any time;
- is stored **only as a SHA-256 hash** on the server — the plaintext is shown **exactly once** at creation.

### Scopes

| Scope | Who can call | Example endpoints |
|---|---|---|
| Public | anyone (no key) | `GET /api/v1`, `GET /api/v1/ping` |
| User (any valid key) | key owner's account | `GET /api/v1/me`, `GET /api/v1/stats`, `GET /api/v1/teams`, `POST /api/v1/me/redeem`, squad actions… |
| Admin (admin-owned key) | key whose owner has `is_admin = true` | `GET /api/v1/admin/*`, `POST /api/v1/admin/*` |

> **No login step.** The API key **is** the authentication — there is no `auth/login` endpoint. Send your key with each request and you are immediately acting as the key's owner (no session, no cookie, no password needed).

### Error format

```json
{ "ok": false, "code": "unauthorized", "error": "Missing API key. Send header  X-API-Key: <your key>" }
```

| HTTP | code | Meaning |
|---|---|---|
| 401 | `unauthorized` | missing / invalid / revoked / expired key |
| 403 | `forbidden` | valid key, but endpoint needs an admin key |
| 403 | `origin_not_allowed` | key is locked to specific origins and the request's `Origin` doesn't match |
| 404 | `not_found` / `user_not_found` | unknown endpoint / user |
| 405 | `method_not_allowed` | wrong HTTP verb |
| 429 | `rate_limited` | too many requests (default **240 req/min per key**; `Retry-After: 60`) |
| 500 | `server_error` | internal error |

---

## 2. Quick start (curl)

```bash
BASE="https://your-app-domain"

# 1) check the API is alive (no key needed)
curl $BASE/api/v1/ping

# 2) who am I + credits (with your key)
curl -H "X-API-Key: cdx_sk_yourkey" $BASE/api/v1/me

# 3) redeem a coupon as the key owner
curl -X POST -H "X-API-Key: cdx_sk_yourkey" -H "Content-Type: application/json" \
     -d '{"code":"CDX-ABCD1234"}' $BASE/api/v1/me/redeem

# 4) start a guild generation (costs credits per generated account)
curl -X POST -H "X-API-Key: cdx_sk_yourkey" -H "Content-Type: application/json" \
     -d '{"guild_id":"3101807266","count":4,"region":"BD"}' $BASE/api/v1/me/start_guild
```

JavaScipt (browser / Node):

```js
const API = "https://your-app-domain";
const KEY = "cdx_sk_yourkey";

async function api(path, method = "GET", body) {
  const res = await fetch(API + "/api/v1" + path, {
    method,
    headers: { "Content-Type": "application/json", "X-API-Key": KEY },
    body: body ? JSON.stringify(body) : undefined,
  });
  return res.json();
}

api("/me").then(console.log);
```

---

## 3. Endpoint reference

### 3.1 Meta (public)

| Method | Path | Description |
|---|---|---|
| GET | `/api/v1` | API info + full endpoint list |
| GET | `/api/v1/ping` | liveness check → `{ok, pong, app, api_version, time}` |

### 3.2 No login — the API key IS the authentication

There is **no `/auth/login`, no session token, no password step**. Every request simply carries `X-API-Key: <key>` and the server acts as that key's owner. To "log out" a key, revoke it (`POST /api/v1/admin/keys/revoke`) or regenerate it with a new secret.

To create a new user account (as admin): `POST /api/v1/admin/user/action` with `{"action":"create_user","username":"...","password":"...","credits":n}` — then create an API key for that user.

### 3.3 The key owner's account ("me" = the user the key belongs to)

| Method | Path | Body / Query | Description |
|---|---|---|---|
| GET | `/api/v1/me` | — | `{username, is_admin, credits, guilds, is_guest}` |
| POST | `/api/v1/me/change_password` | `{old_password, new_password}` | Change account password (min 4 chars). |
| GET | `/api/v1/me/history` | — | This user's launch history (`guilds` array with `current_bots`). |
| POST | `/api/v1/me/redeem` | `{code}` | Redeem a coupon → `{credits_added, new_balance}`. |
| POST | `/api/v1/me/start_guild` | `{guild_id (or clan_id), count (1-4), region?}` | Start generating a squad of bots for this user. **Charges credits only for successfully generated accounts.** Returns `{ok, pending:true, credits_left, message}` — progress via `/api/v1/progress`. Fails if another launch is running or credits < count. |
| GET | `/api/v1/me/squad_info` | `?clan_id=...` or `?group_id=...` | Bot credentials/tokens for a squad owned by the user. |
| GET | `/api/v1/notices` | — | Active site-wide notices. |

### 3.4 Live dashboard data (any valid key)

These mirror the website dashboard `/api/*` endpoints 1:1 (same JSON shapes).

| Method | Path | Description |
|---|---|---|
| GET | `/api/v1/stats` | Full dashboard snapshot: accounts, logs, totals, glory, uptime, clans, create progress… |
| GET | `/api/v1/state` | Lightweight state: creating, accounts list, team groups. |
| GET | `/api/v1/progress` | Account-creation progress (poll while `start_guild` runs). |
| GET | `/api/v1/teams` | All squads with live bot status, clan info, glory, exp (heavy; auto-refreshes clan info). |
| GET | `/api/v1/clan/info?clan_id=...&region=BD&refresh=1` | Live clan info fetch. |
| POST | `/api/v1/clan/reset_baseline` | `{clan_id, region?}` — reset a clan's glory baseline. |
| POST | `/api/v1/logs/clear` | **admin** — clear live console logs. |

### 3.5 Squad / bot control (any valid key — same as dashboard buttons)

| Method | Path | Body | Description |
|---|---|---|---|
| POST | `/api/v1/account/add` | `{uid, password}` | Start a bot worker for a UID. |
| POST | `/api/v1/account/delete` | `{uid}` (or `auth_uid`) | Stop worker and remove the account from live state. |
| POST | `/api/v1/account/refresh` | `{uid}` | Refresh account profile. |
| POST | `/api/v1/account/pause` | `{uid}` | Toggle pause for one account → `{status, is_paused}`. |
| POST | `/api/v1/account/pause_all` | `{}` | Toggle pause for ALL accounts. |
| POST | `/api/v1/account/restart` | `{uid}` | Restart a single bot worker. |
| POST | `/api/v1/team/action` | `{group_id \| clan_id, action: "pause"\|"resume"\|"toggle_pause"\|"restart"}` | Squad-level control → `{ok, affected}`. |
| POST | `/api/v1/team/delete` | `{group_id \| clan_id}` | Stop all bots of a squad and delete its file → `{ok, deleted}`. |

### 3.6 Admin (API key must belong to an admin user)

| Method | Path | Body | Description |
|---|---|---|---|
| POST | `/api/v1/create_team` | `{region?, clan_id?, count (1-4)}` | Create CDX bots directly (bypasses user credits; global lock applies). |
| GET | `/api/v1/admin/stats` | — | `{total_users, total_credits, total_spent, total_coupons, total_glory, total_matches, online_bots, total_bots, active_matches}` |
| GET | `/api/v1/admin/users` | — | All users (credits, guilds, `launch_count`, `last_active`, `is_admin`). |
| POST | `/api/v1/admin/user/action` | `action` = `create_user` `{username, password, credits?}` · `set_credits` `{username, credits}` · `reset_password` `{username, password}` · `delete_user` `{username}` | User management. |
| POST | `/api/v1/admin/credits/add` | `{username, amount}` (amount may be negative) | Adjust credits → `{ok, new_balance}`. |
| GET | `/api/v1/admin/coupons` | — | All coupons. |
| POST | `/api/v1/admin/coupons/create` | `{credits (≥1), count (1-20)}` | Create coupon(s) → `{ok, code, codes, credits, count}`. Codes look like `CDX-XXXXXXXX`. |
| POST | `/api/v1/admin/coupons/delete` | `{code}` or `{mode:"used"}` | Delete one coupon, or all redeemed coupons. |
| GET | `/api/v1/admin/notices` | — | All notices (including inactive). |
| POST | `/api/v1/admin/notices/create` | `{title, message}` | Publish a site-wide notice. |
| POST | `/api/v1/admin/notices/dismiss` | `{id}` | Delete a notice. |
| GET | `/api/v1/admin/settings` | — | Engine settings. |
| POST | `/api/v1/admin/settings` | any of `{max_concurrent_matches, match_idle_timeout, match_search_timeout, token_cache_ttl}` | Update engine live tuning. |
| POST | `/api/v1/admin/bulk` | `{action}` = `clear_logs` · `sync_guilds` · `pause_all` · `resume_all` · `restart_all` | Master bulk actions. |
| GET | `/api/v1/admin/logs` | — | Last 150 console logs. |
| GET | `/api/v1/admin/history` | — | Launch history across all users (latest 500). |
| GET | `/api/v1/admin/squads` | — | Same as `/api/v1/teams`. |
| GET | `/api/v1/admin/keys` | — | List all API keys (metadata only — never the secret). |
| POST | `/api/v1/admin/keys/create` | `{username, label?, expires_days?, allowed_origins?}` | Create a key for a user → **`api_key` shown once**. `allowed_origins` = comma string or array, e.g. `["https://site1.com"]`. |
| POST | `/api/v1/admin/keys/revoke` | `{id, revoked: true\|false}` | Revoke / re-enable a key. |
| POST | `/api/v1/admin/keys/regenerate` | `{id}` | Invalidate old secret, get a new `api_key` (shown once). |
| POST | `/api/v1/admin/keys/delete` | `{id}` | Permanently delete a key. |

Notes:
- `/api/v1/admin/squads` and `/api/v1/teams` are identical.
- Creation endpoints are async: `start_guild` / `create_team` return immediately; poll `/api/v1/progress` for `creating`, `create_meta`, `create_progress`.

---

## 4. Admin Panel — API Keys management (cookie-authenticated routes)

The Admin Panel uses its own cookie session (not API keys) for these:

| Method | Path | Body | Description |
|---|---|---|---|
| POST | `/api/admin/login` | `{password}` | Admin login (sets `session` cookie). |
| GET | `/api/admin/api_keys` | — | `{ok, keys:[...], users:[...]}` |
| POST | `/api/admin/api_keys/create` | `{username, label?, expires_days?, allowed_origins?}` | → `{ok, api_key, key, warning}` |
| POST | `/api/admin/api_keys/revoke` | `{id, revoked: true\|false}` | Revoke / enable. |
| POST | `/api/admin/api_keys/regenerate` | `{id}` | New secret (old one dies immediately). |
| POST | `/api/admin/api_keys/delete` | `{id}` | Delete permanently. |

### Key record fields

```json
{
  "id": "k_e20f422fa3",
  "prefix": "cdx_sk_TQlH8izj…",
  "label": "razib-site",
  "owner": "razib",
  "created": 1797306086.59,
  "created_by": "__admin__",
  "revoked": false,
  "revoked_at": null,
  "expires_at": null,
  "allowed_origins": ["https://razib.example.com"],
  "requests": 15,
  "last_used": 1797306096.33,
  "last_ip": "127.0.0.1"
}
```

---

## 5. Security model (summary)

1. **Keys never stored in plaintext** — only SHA-256 hashes in `DATA_DIR/api_keys.json`; plaintext shown once at creation/regeneration.
2. **Per-user ownership** — a key acts as its owner; user endpoints only see that user's own data; admin endpoints require a key owned by an `is_admin` user.
3. **Origin lock (optional)** — set `allowed_origins` on a key and any request whose `Origin` header doesn't match gets `403 origin_not_allowed`. Great for handing a key to a specific customer website. Leave empty to allow any origin (public).
4. **Expiry (optional)** — `expires_days` makes the key die automatically.
5. **Rate limit** — 240 requests/min per key (env `API_V1_RATE_LIMIT`).
6. **CORS preflight** supported (`OPTIONS /api/v1/*` → 204 with allow headers).
7. **Revocation is instant** — revoked/expired/deleted keys are rejected on the next request.
8. **Audit** — key create/revoke/regenerate events are written to the live console log (`[API] ...`).

### Try it with the browser console on your website

```js
fetch("/api/v1/me", { headers: { "X-API-Key": "cdx_sk_yourkey" } }).then(r => r.json()).then(console.log)
```

---

## 6. Deployment notes

- No new environment variables are required. Optional: `API_V1_RATE_LIMIT` (requests per minute per key, default `240`; `0` disables).
- Keys are persisted in `DATA_DIR/api_keys.json` — with a Railway Volume mounted at `/data` they survive redeploys (same as users/coupons).
- The existing cookie-based `/api/*` routes are **unchanged** — the website dashboard works exactly as before; `/api/v1/*` is purely additive.
- API v1 endpoints bypass the first-visit guest-session middleware (they authenticate by key, not cookie).
