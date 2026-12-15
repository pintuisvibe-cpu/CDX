# CDX GLORY API — AI Integration Prompt (copy-paste for any AI)

Give the prompt below to any AI (ChatGPT, Claude, Gemini, Cursor, etc.), fill in your `BASE_URL` and `API_KEY`, and it can integrate this API into your website or build a brand-new site around it without any trouble.

---

## 📋 PROMPT (copy everything below this line)

```
You are an expert full-stack web developer. I have a REST API called "CDX GLORY API v1" and I want you to integrate it into my website. Below is the complete API specification. Follow it EXACTLY — do not invent endpoints, fields, or behaviour.

=== API BASICS ===
Base URL: https://YOUR-APP-DOMAIN        (replace with your real deployed URL; e.g. https://xxxx.up.railway.app)
API Key : cdx_sk_YOUR_API_KEY_HERE       (created by the admin in the Admin Panel → API Keys section)
Auth    : EVERY protected request must send the header   X-API-Key: <API_KEY>
          (alternative: ?api_key=<API_KEY> query param is accepted but the header is preferred)
Body    : all POST requests take JSON with Content-Type: application/json
Responses: always JSON. Success shape = { "ok": true, ...fields }. Error shape = { "ok": false, "code": "...", "error": "human readable message" }.

=== AUTH / ERROR HANDLING ===
- 401 code=unauthorized       → missing/invalid/revoked/expired API key → show "API key invalid — contact admin".
- 403 code=forbidden          → this endpoint needs an admin-owned key.
- 403 code=origin_not_allowed → key is locked to specific website origins (the request Origin doesn't match).
- 429 code=rate_limited       → 240 requests/minute per key. Back off and retry after 60s (Retry-After header).
- 404 code=not_found          → unknown endpoint.
Always check `if (!data.ok)` and surface `data.error` to the user.

=== ENDPOINTS (method, path, body/query, meaning) ===

-- PUBLIC (no key) --
GET  /api/v1                          → API info + full endpoint list
GET  /api/v1/ping                     → { ok, pong, app, api_version, time }

-- NO LOGIN ENDPOINT --
IMPORTANT: There is NO login / logout / session endpoint. The API key IS the authentication.
Do NOT build any login form that calls the API. Every request just sends the header  X-API-Key: <key>
and the server immediately acts as the key's owner. Do not store or send passwords for API auth.
(To create a new user account, the ADMIN uses POST /api/v1/admin/user/action action=create_user,
then creates a key for that user with POST /api/v1/admin/keys/create.)

-- "ME" = the user account that owns the API key --
GET  /api/v1/me                       → { ok, username, is_admin, credits, guilds, is_guest }
POST /api/v1/me/change_password       body { old_password, new_password }  (min 4 chars)
GET  /api/v1/me/history               → { ok, history: [ { guild_id/clan_id, count, region, at, credits_charged, current_bots } ] }
POST /api/v1/me/redeem                body { code }                    → { ok, credits_added, new_balance }
POST /api/v1/me/start_guild           body { guild_id (or clan_id), count: 1-4, region?: "BD" }
     → { ok, pending: true, credits_left, message }
     Starts generating a squad of bots for the key owner. Credits are charged ONLY for successfully generated accounts (count credits needed up front; failed generation costs 0). Only ONE launch can run at a time globally.
     Poll GET /api/v1/progress until creating=false to follow progress.
GET  /api/v1/me/squad_info?clan_id=...   (or ?group_id=...)   → { ok, bots: [ {nickname, account_id, auth_uid, password, token, level, region} ] }
GET  /api/v1/notices                  → { ok, notices: [ {id, title, message, active, created} ] }

-- LIVE DASHBOARD DATA (any valid key) --
GET  /api/v1/stats                    → big snapshot: { accounts[], logs[], total_accounts, total_online, total_matches, total_matches_started, total_active_matches, total_gained_exp, total_glory, real_weekly_glory, real_weekly_gained, uptime, exp_per_hour, matches_per_hour, creating, create_meta, create_progress[], team_size, max_concurrent_matches, clans{...} }
GET  /api/v1/state                    → { creating, create_meta, create_progress[], accounts[], team_groups[] }
GET  /api/v1/progress                 → { creating, create_meta, create_progress[] }
GET  /api/v1/teams                    → { ok, teams: [ { group_id, clan_id, clan_name, clan_info{...}, accounts[], bots_live[ {uid, auth_uid, nickname, status, is_paused, active_matches, matches_played, level, exp, gained_exp, clan_glory, gained_glory, in_guild, last_match_time, avatar_id, banner_id} ], alive_bots, active_matches, matches_played, total_gained_exp, uptime_seconds, region, group_glory, group_glory_gained, guild_members_matched } ], max_concurrent_matches }
GET  /api/v1/clan/info?clan_id=...&region=BD&refresh=1   → live clan info object
POST /api/v1/clan/reset_baseline      body { clan_id, region? }
POST /api/v1/logs/clear               → ADMIN KEY ONLY, clears console logs

-- SQUAD / BOT CONTROL (any valid key, same as dashboard buttons) --
POST /api/v1/account/add              body { uid, password }             → starts a bot worker
POST /api/v1/account/delete           body { uid }                       → stops worker + removes account
POST /api/v1/account/refresh          body { uid }                       → refresh profile
POST /api/v1/account/pause            body { uid }                       → { status, is_paused }
POST /api/v1/account/pause_all        body {}                            → { status, all_paused }
POST /api/v1/account/restart          body { uid }
POST /api/v1/team/action              body { group_id | clan_id, action: "pause" | "resume" | "toggle_pause" | "restart" }   → { ok, affected }
POST /api/v1/team/delete              body { group_id | clan_id }       → { ok, deleted }

-- ADMIN (key must belong to an admin user) --
POST /api/v1/create_team              body { region?, clan_id?, count:1-4 }
GET  /api/v1/admin/stats              → { total_users, total_credits, total_spent, total_coupons, total_coupon_credits, total_glory, total_matches, online_bots, total_bots, active_matches }
GET  /api/v1/admin/users              → { ok, users: [ {username, credits, guilds, created, launch_count, last_active, is_admin} ] }
POST /api/v1/admin/user/action        body { action, ... }   action = "create_user" {username, password, credits?} | "set_credits" {username, credits} | "reset_password" {username, password} | "delete_user" {username}
POST /api/v1/admin/credits/add        body { username, amount }   (amount can be negative)   → { ok, new_balance }
GET  /api/v1/admin/coupons            → { ok, coupons: [ {code, credits, created, used_by, used_at} ] }
POST /api/v1/admin/coupons/create     body { credits (>=1), count (1-20) }  → { ok, code, codes[], credits, count }  (codes like CDX-XXXXXXXX)
POST /api/v1/admin/coupons/delete     body { code }  or  { mode: "used" }   → { ok, removed }
GET  /api/v1/admin/notices            → all notices (incl. inactive)
POST /api/v1/admin/notices/create     body { title, message }
POST /api/v1/admin/notices/dismiss    body { id }
GET  /api/v1/admin/settings           → { ok, max_concurrent_matches, match_idle_timeout, match_search_timeout, token_cache_ttl }
POST /api/v1/admin/settings           body: any subset of { max_concurrent_matches, match_idle_timeout, match_search_timeout, token_cache_ttl }
POST /api/v1/admin/bulk               body { action: "clear_logs" | "sync_guilds" | "pause_all" | "resume_all" | "restart_all" }
GET  /api/v1/admin/logs               → last 150 console logs
GET  /api/v1/admin/history            → launch history across all users (latest 500)
GET  /api/v1/admin/squads             → same as /api/v1/teams
GET  /api/v1/admin/keys               → key list (metadata only, never secrets)
POST /api/v1/admin/keys/create        body { username, label?, expires_days?, allowed_origins? }  → { ok, api_key (SHOWN ONCE), key{...} }
POST /api/v1/admin/keys/revoke        body { id, revoked: true|false }
POST /api/v1/admin/keys/regenerate    body { id }   → { ok, api_key (SHOWN ONCE), key{...} }  old key dies immediately
POST /api/v1/admin/keys/delete        body { id }

=== IMPORTANT RULES FOR THE INTEGRATION ===
1. NEVER hardcode the API key into client-side JavaScript on a public website if you can avoid it. Recommended: keep the key in a server-side environment variable (e.g. .env) and proxy requests through your own backend (e.g. /api/my-proxy → forwards to BASE_URL/api/v1/... with the X-API-Key header). If the site is purely static, put the key in one config constant and warn me it will be visible to visitors — and ask the admin to lock the key to my domain via allowed_origins.
2. CORS: the API sends Access-Control-Allow-Origin for the browser. If the key is locked to origins (allowed_origins), requests must come from those exact origins (scheme + host, no trailing slash).
3. Use the documented JSON shapes as-is. Do NOT rename fields like ok, error, code, credits, guild_id, clan_id, group_id.
4. Handle loading/error states: show data.error when ok=false; on 429 wait ~60s before retry; on 401 tell the user to contact the admin for a new key.
5. After POST /api/v1/me/start_guild, poll GET /api/v1/progress every 2–3 seconds while creating=true and show create_progress/create_meta as a progress UI.
6. For bot control UIs, endpoints take group_id (squad) or clan_id; use GET /api/v1/teams to list squads and their bots' live statuses (status values include CONNECTING, ONLINE, IN_MATCH, SEARCHING, IN_TEAM, JOINING, PAUSED).
7. Times are Unix epoch seconds. Dates like created/last_used/at are epoch seconds too.
8. Rate limit is 240 req/min per key — don't poll faster than every 2–3 seconds per screen.

=== WHAT I WANT YOU TO BUILD ===
[Describe your website here. Examples:]
- "A user dashboard page with: credits balance, redeem coupon form, start guild generation form (guild id + count 1-4 + region select), live progress bar, my history table, live bots list with pause/resume buttons."
- "An admin dashboard with: stats cards, users table (add credits, reset password, delete), coupon generator, notices manager, engine settings form, live logs viewer, API keys manager (create / revoke / regenerate / delete key, show new key once with copy button)."
- "Landing page + the full dashboard inspired by the CDX GLORY design (dark gold theme) — NO login page needed, the API key is already configured."

Write clean, modern, responsive code (HTML/CSS/JS or React/Next.js — my stack is [YOUR STACK HERE]). Include the API helper module first (with BASE_URL and API_KEY pulled from env/config), then build the pages. Explain how to set the environment variables, and list every API call used per page.
```

---

## 📌 What to fill in before giving the prompt to an AI

| Placeholder | What to put |
|---|---|
| `https://YOUR-APP-DOMAIN` | Your deployed app URL (Railway domain or custom domain) |
| `cdx_sk_YOUR_API_KEY_HERE` | A key from **Admin Panel → API Keys** (for a user: create for that user; for admin features: key owned by `admin`) |
| `[YOUR STACK HERE]` | e.g. `Next.js`, `React + Vite`, `plain HTML/JS`, `Laravel`, `PHP` |
| `[Describe your website here]` | Exactly which pages/features you want the AI to build |

## 🔐 Quick security tips for handing keys to users

- **Admin Panel → API Keys**-এ key বানানোর সময় `Allowed origins`-এ user-এর site-er domain din (e.g. `https://user-site.com`). Tahole sei domain chara onno kothao key kaj korbe na.
- `Expires in days` diye expiry set korte paren.
- Key leak hole `Revoke` (turant bondho) ba `New key` (notun secret, purono ta invalid).
- Website-er frontend-e key rakha jodi must hoy, tahole oboshhoi origin lock koren — tahole key copy korleo onno site-e chalbe na.
- `admin` user-er key kokhono third-party ke diben na — shudhu apnar nijer admin panel/bash-er jonno rakhben.
