# Fixes and verification notes

## Fixes in this build
- Registered all five cookie-authenticated `/api/admin/api_keys*` routes. The prior build had the API key handlers and UI but did not register these routes, causing the panel's “Unable to load API keys” failure (404).
- Added an API-key list UI with visible HTTP/server errors and escaped rendered values.
- Preserved API-key v1 dispatcher registration and ensured `/api/v1` auth flows use the API session.
- Updated account generation names and fallback nicknames to `CDX` plus seven superscript digits; coupon codes/defaults use `CDX-` / `CDX-PRO-GLORY` / `CDX-WELCOME`.
- Updated user-facing template branding to CDX. Protocol module/function identifiers remain unchanged to avoid altering game packet behavior.
- Guild generation now reports pending status and charges/logs credits only for successfully generated accounts; admin user listing includes launch count, last active, and admin status.
- App JSON stores and team data use `DATA_DIR`, enabling Railway Volume persistence. Templates/assets remain packaged with the app.
- Added Railway deployment guide and Procfile.

## Verification performed
- `python -m py_compile app.py api_system.py guest_generator.py br_engine.py` — passed.
- Nickname format test — passed (`CDX` followed by exactly seven superscript digits, no underscore).
- aiohttp TestClient checks — passed: `/api/v1`, `/api/v1/ping`, unauthenticated `/api/v1/me` 401, admin login, admin key management route, admin HTML hooks (`#apikeys`, `loadApiKeys`, `akCreate`, `eng-delay`).
- User key checks — passed: `/me`, `/stats`, `/teams`, `/notices` return 200; user key receives 403 for admin stats.
- Admin key checks — passed: admin stats/users/keys/settings, CDX coupon prefix, `new_match_delay` setting.
- Key lifecycle and origin checks — passed: origin mismatch 403, revoke invalidates old key, regenerate replaces old key and new key works, delete succeeds.
- Temporary verification user/coupon data were restored/cleaned; test API keys were held in a temporary data directory.

Live account creation against Garena/Free Fire was not run as part of local verification; it depends on external services and could create real accounts.
