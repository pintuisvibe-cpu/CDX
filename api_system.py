# -*- coding: utf-8 -*-
# ==============================================================================
#  CDX GLORY — API v1 System (API-Key authenticated external access layer)
# ==============================================================================
#  Everything the dashboard and the admin panel can do is exposed under
#  /api/v1/* and authenticated with an API key created from the Admin Panel
#  (Admin Panel -> API Keys).
#
#  * Header:        X-API-Key: cdx_sk_xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
#  * Query (alt):   ?api_key=cdx_sk_xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
#
#  Security notes:
#  - Only SHA-256 hashes of keys are stored on disk (data/api_keys.json).
#    The plaintext key is shown exactly ONCE, at creation time.
#  - Each key belongs to one user account ("owner") and acts as that user.
#    Admin-only endpoints require a key whose owner has is_admin = True.
#  - Optional per-key origin allow-list (allowed_origins) locks a key to
#    specific websites (CORS). Optional expiry (expires_at). Revoke anytime.
#  - Simple in-memory rate limit per key (API_V1_RATE_LIMIT, default 240/min).
# ==============================================================================

import hashlib
import hmac
import json
import os
import secrets
import time
from collections import deque
from typing import Any, Dict, List, Optional, Tuple

import aiohttp.web

API_VERSION = "1.0"
KEY_TOKEN_PREFIX = "cdx_sk_"
try:
    DEFAULT_RATE_LIMIT = int(os.environ.get("API_V1_RATE_LIMIT", "240") or "240")
except Exception:
    DEFAULT_RATE_LIMIT = 240


# ==================== HELPERS ====================

def normalize_origins(value: Any) -> List[str]:
    """Normalize an origin allow-list (list or comma/newline separated string)."""
    if value is None:
        return []
    if isinstance(value, str):
        items = [x.strip() for x in value.replace("\n", ",").split(",")]
    elif isinstance(value, (list, tuple)):
        items = [str(x).strip() for x in value]
    else:
        items = []
    out: List[str] = []
    for o in items:
        if not o:
            continue
        if not (o.startswith("http://") or o.startswith("https://")):
            continue
        o = o.rstrip("/")
        if o not in out:
            out.append(o)
        if len(out) >= 30:
            break
    return out


class RateLimiter:
    """Tiny sliding-window rate limiter (in memory, per key id / per ip)."""

    def __init__(self, limit: int = 240, window: float = 60.0):
        self.limit = limit
        self.window = window
        self._hits: Dict[str, deque] = {}

    def allow(self, bucket: str) -> bool:
        if self.limit <= 0:
            return True
        now = time.time()
        dq = self._hits.get(bucket)
        if dq is None:
            if len(self._hits) > 5000:
                # prune empty buckets
                for k in [k for k, v in self._hits.items() if not v]:
                    self._hits.pop(k, None)
            dq = deque()
            self._hits[bucket] = dq
        cutoff = now - self.window
        while dq and dq[0] < cutoff:
            dq.popleft()
        if len(dq) >= self.limit:
            return False
        dq.append(now)
        return True


# ==================== API KEY STORE ====================

class ApiKeyStore:
    """File-backed API key store. Keys are stored as SHA-256 hashes only."""

    def __init__(self, path: str):
        self.path = path
        self._data: Optional[Dict[str, dict]] = None

    # ---------- persistence ----------
    def _load(self) -> Dict[str, dict]:
        if self._data is None:
            try:
                with open(self.path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if not isinstance(data, dict):
                    data = {}
            except Exception:
                data = {}
            self._data = data
        return self._data

    def _save(self) -> None:
        data = self._load()
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        os.replace(tmp, self.path)

    # ---------- internals ----------
    @staticmethod
    def _hash(plain: str) -> str:
        return hashlib.sha256(plain.encode("utf-8")).hexdigest()

    @staticmethod
    def _new_id() -> str:
        return "k_" + secrets.token_hex(5)

    @staticmethod
    def _new_key() -> str:
        return KEY_TOKEN_PREFIX + secrets.token_urlsafe(32)

    @staticmethod
    def _prefix(plain: str) -> str:
        return plain[: len(KEY_TOKEN_PREFIX) + 8] + "…"

    @staticmethod
    def _public_view(rec: dict) -> dict:
        return {
            "id": rec.get("id"),
            "prefix": rec.get("prefix"),
            "label": rec.get("label", ""),
            "owner": rec.get("owner", ""),
            "created": rec.get("created", 0),
            "created_by": rec.get("created_by", ""),
            "revoked": bool(rec.get("revoked", False)),
            "revoked_at": rec.get("revoked_at"),
            "expires_at": rec.get("expires_at"),
            "allowed_origins": list(rec.get("allowed_origins") or []),
            "requests": int(rec.get("requests", 0) or 0),
            "last_used": rec.get("last_used"),
            "last_ip": rec.get("last_ip", ""),
        }

    # ---------- public API ----------
    def list_keys(self) -> List[dict]:
        data = self._load()
        out = [self._public_view(r) for r in data.values()]
        out.sort(key=lambda r: r.get("created", 0), reverse=True)
        return out

    def get_key(self, key_id: str) -> Optional[dict]:
        rec = self._load().get(key_id)
        return self._public_view(rec) if rec else None

    def create(self, owner: str, label: str = "", expires_days: Optional[int] = None,
               allowed_origins: Optional[List[str]] = None,
               created_by: str = "admin") -> Tuple[dict, str]:
        data = self._load()
        plain = self._new_key()
        now = time.time()
        kid = self._new_id()
        while kid in data:
            kid = self._new_id()
        rec = {
            "id": kid,
            "hash": self._hash(plain),
            "prefix": self._prefix(plain),
            "label": (label or "").strip()[:80],
            "owner": str(owner).strip().lower(),
            "created": now,
            "created_by": str(created_by or "admin"),
            "revoked": False,
            "revoked_at": None,
            "expires_at": (now + int(expires_days) * 86400) if expires_days else None,
            "allowed_origins": normalize_origins(allowed_origins),
            "requests": 0,
            "last_used": None,
            "last_ip": "",
        }
        data[kid] = rec
        self._save()
        return self._public_view(rec), plain

    def set_revoked(self, key_id: str, revoked: bool = True) -> Optional[dict]:
        data = self._load()
        rec = data.get(key_id)
        if not rec:
            return None
        rec["revoked"] = bool(revoked)
        rec["revoked_at"] = time.time() if revoked else None
        self._save()
        return self._public_view(rec)

    def delete(self, key_id: str) -> bool:
        data = self._load()
        if key_id not in data:
            return False
        del data[key_id]
        self._save()
        return True

    def regenerate(self, key_id: str) -> Optional[Tuple[dict, str]]:
        data = self._load()
        rec = data.get(key_id)
        if not rec:
            return None
        plain = self._new_key()
        rec["hash"] = self._hash(plain)
        rec["prefix"] = self._prefix(plain)
        rec["revoked"] = False
        rec["revoked_at"] = None
        rec["requests"] = 0
        rec["last_used"] = None
        rec["last_ip"] = ""
        self._save()
        return self._public_view(rec), plain

    def verify(self, plain: str) -> Optional[dict]:
        """Return the public view of the key record if the plaintext key is
        valid (exists, not revoked, not expired). Otherwise None."""
        if not plain:
            return None
        h = self._hash(plain)
        data = self._load()
        for rec in data.values():
            stored = str(rec.get("hash", ""))
            if stored and hmac.compare_digest(stored, h):
                if rec.get("revoked"):
                    return None
                exp = rec.get("expires_at")
                if exp and time.time() > float(exp):
                    return None
                return self._public_view(rec)
        return None

    def touch(self, key_id: str, ip: str = "") -> None:
        data = self._load()
        rec = data.get(key_id)
        if not rec:
            return
        rec["requests"] = int(rec.get("requests", 0) or 0) + 1
        rec["last_used"] = time.time()
        rec["last_ip"] = ip or ""
        self._save()


# ==================== WEB SETUP / DISPATCHER ====================

def setup(app: aiohttp.web.Application, ctx: dict) -> "ApiKeyStore":
    """Register the /api/v1/* wildcard dispatcher on `app`.

    `ctx` is the app module's globals() dict — every handler is reused from
    the main module so behaviour stays 100% identical to the website.
    Returns the created ApiKeyStore (also stored as ctx["_API_KEYS"]).
    """
    store = ApiKeyStore(os.path.join(ctx["DATA_DIR"], "api_keys.json"))
    ctx["_API_KEYS"] = store
    limiter = RateLimiter(DEFAULT_RATE_LIMIT, 60.0)

    # NOTE: There is NO login endpoint. The API key IS the authentication —
    # every request simply carries  X-API-Key: <key>  and acts as the key owner.

    def J(data, status: int = 200):
        return aiohttp.web.json_response(data, status=status)

    def err(code: str, message: str, status: int = 400):
        return J({"ok": False, "code": code, "error": message}, status=status)

    async def _json_body(request) -> dict:
        try:
            data = await request.json()
            return data if isinstance(data, dict) else {}
        except Exception:
            return {}

    # ---------- handlers that reuse the original website handlers ----------
    def wrap(name: str):
        async def h(request, session, key_rec):
            request["api_session"] = session
            resp = await ctx[name](request)
            try:
                payload = json.loads(resp.text) if resp.text else {}
            except Exception:
                payload = {"ok": True}
            if not isinstance(payload, dict):
                payload = {"ok": True, "data": payload}
            return resp.status, payload
        return h

    # ---------- new native v1 handlers ----------
    async def h_info(request, session, key_rec):
        endpoints = sorted({(f"{m} /api/v1/{t}" if t else f"{m} /api/v1")
                            for (m, t) in ROUTES.keys()})
        return 200, {
            "ok": True,
            "name": "CDX GLORY API",
            "api_version": API_VERSION,
            "auth": "Send header  X-API-Key: <your key>  (or ?api_key=<key>)",
            "endpoints": endpoints,
        }

    async def h_ping(request, session, key_rec):
        return 200, {
            "ok": True, "pong": True,
            "app": "CDX BR RANK GLORY",
            "api_version": API_VERSION,
            "time": int(time.time()),
        }

    async def h_me(request, session, key_rec):
        users = ctx["load_users"]()
        u = users.get(session["username"], {})
        return 200, {
            "ok": True,
            "username": session["username"],
            "is_admin": bool(session["is_admin"]),
            "credits": int(u.get("credits", 0) or 0),
            "guilds": u.get("guilds", []),
            "is_guest": bool(u.get("is_guest", False)),
        }

    async def h_logs_clear(request, session, key_rec):
        ctx["bot_state"].logs = []
        return 200, {"ok": True}

    # ---------- API key management (admin scope) ----------
    async def h_keys_list(request, session, key_rec):
        return 200, {"ok": True, "keys": store.list_keys()}

    async def h_keys_create(request, session, key_rec):
        body = await _json_body(request)
        owner = str(body.get("username") or body.get("owner") or session["username"]).strip().lower()
        users = ctx["load_users"]()
        if owner not in users:
            return 404, {"ok": False, "code": "user_not_found",
                         "error": f"User '{owner}' not found. Create the user first (admin/user/action with action=create_user)."}
        label = str(body.get("label") or "").strip()
        exp = body.get("expires_days")
        try:
            exp = int(exp) if exp not in (None, "", 0, "0") else None
        except Exception:
            exp = None
        origins = normalize_origins(body.get("allowed_origins"))
        rec, plain = store.create(owner=owner, label=label, expires_days=exp,
                                  allowed_origins=origins, created_by=session["username"])
        try:
            ctx["bot_state"].log(f"[API] Key {rec['id']} created for @{owner} by @{session['username']}", "info")
        except Exception:
            pass
        return 201, {
            "ok": True,
            "api_key": plain,
            "key": rec,
            "warning": "Save this key now — it is shown only once and cannot be recovered.",
        }

    async def h_keys_revoke(request, session, key_rec):
        body = await _json_body(request)
        kid = str(body.get("id") or "").strip()
        if not kid:
            return 400, {"ok": False, "code": "bad_request", "error": "Key id is required."}
        if "revoked" in body:
            want = bool(body.get("revoked"))
        else:
            want = not body.get("enable")  # default: revoke
        rec = store.set_revoked(kid, want)
        if not rec:
            return 404, {"ok": False, "code": "not_found", "error": "Key not found."}
        return 200, {"ok": True, "key": rec}

    async def h_keys_regen(request, session, key_rec):
        body = await _json_body(request)
        kid = str(body.get("id") or "").strip()
        if not kid:
            return 400, {"ok": False, "code": "bad_request", "error": "Key id is required."}
        res = store.regenerate(kid)
        if not res:
            return 404, {"ok": False, "code": "not_found", "error": "Key not found."}
        rec, plain = res
        try:
            ctx["bot_state"].log(f"[API] Key {kid} regenerated for @{rec['owner']} by @{session['username']}", "info")
        except Exception:
            pass
        return 200, {
            "ok": True,
            "api_key": plain,
            "key": rec,
            "warning": "Old key is now invalid. Save the new key — it is shown only once.",
        }

    async def h_keys_delete(request, session, key_rec):
        body = await _json_body(request)
        kid = str(body.get("id") or "").strip()
        if not kid:
            return 400, {"ok": False, "code": "bad_request", "error": "Key id is required."}
        if not store.delete(kid):
            return 404, {"ok": False, "code": "not_found", "error": "Key not found."}
        return 200, {"ok": True, "deleted": kid}

    # ---------- route table ----------
    ROUTES: Dict[Tuple[str, str], tuple] = {
        # meta (no key)
        ("GET", ""): (h_info, "public"),
        ("GET", "ping"): (h_ping, "public"),
        # NOTE: no login/logout/register here — the API key IS the authentication.
        # (User/register/credits management lives under admin/user/action and admin/keys/create.)
        # the key owner's own account
        ("GET", "me"): (h_me, "key"),
        ("POST", "me/change_password"): (wrap("api_change_password"), "key"),
        ("GET", "me/history"): (wrap("api_history"), "key"),
        ("POST", "me/redeem"): (wrap("api_redeem"), "key"),
        ("POST", "me/start_guild"): (wrap("api_start_guild"), "key"),
        ("GET", "me/squad_info"): (wrap("api_squad_info"), "key"),
        ("GET", "notices"): (wrap("api_notices"), "key"),
        # live dashboard data
        ("GET", "stats"): (wrap("api_stats"), "key"),
        ("GET", "state"): (wrap("api_state"), "key"),
        ("GET", "progress"): (wrap("api_progress"), "key"),
        ("POST", "logs/clear"): (h_logs_clear, "admin"),
        ("GET", "teams"): (wrap("api_teams"), "key"),
        ("GET", "clan/info"): (wrap("api_clan_info"), "key"),
        ("POST", "clan/reset_baseline"): (wrap("api_clan_reset_baseline"), "key"),
        # squad / bot control (same as dashboard buttons)
        ("POST", "account/add"): (wrap("api_account_add"), "key"),
        ("POST", "account/delete"): (wrap("api_account_delete"), "key"),
        ("POST", "account/refresh"): (wrap("api_account_refresh"), "key"),
        ("POST", "account/pause"): (wrap("api_account_pause"), "key"),
        ("POST", "account/pause_all"): (wrap("api_account_pause_all"), "key"),
        ("POST", "account/restart"): (wrap("api_account_restart"), "key"),
        ("POST", "team/action"): (wrap("api_team_action"), "key"),
        ("POST", "team/delete"): (wrap("api_team_delete"), "key"),
        # admin
        ("POST", "create_team"): (wrap("api_create_team"), "admin"),
        ("GET", "admin/stats"): (wrap("api_admin_stats"), "admin"),
        ("GET", "admin/users"): (wrap("api_admin_users"), "admin"),
        ("POST", "admin/user/action"): (wrap("api_admin_user_action"), "admin"),
        ("POST", "admin/credits/add"): (wrap("api_admin_add_credits"), "admin"),
        ("GET", "admin/coupons"): (wrap("api_admin_coupons"), "admin"),
        ("POST", "admin/coupons/create"): (wrap("api_admin_create_coupon"), "admin"),
        ("POST", "admin/coupons/delete"): (wrap("api_admin_coupon_delete"), "admin"),
        ("GET", "admin/notices"): (wrap("api_admin_notices"), "admin"),
        ("POST", "admin/notices/create"): (wrap("api_admin_notice_create"), "admin"),
        ("POST", "admin/notices/dismiss"): (wrap("api_admin_notice_dismiss"), "admin"),
        ("GET", "admin/settings"): (wrap("api_admin_settings"), "admin"),
        ("POST", "admin/settings"): (wrap("api_admin_settings"), "admin"),
        ("POST", "admin/bulk"): (wrap("api_admin_bulk_action"), "admin"),
        ("GET", "admin/logs"): (wrap("api_admin_logs"), "admin"),
        ("GET", "admin/history"): (wrap("api_admin_history"), "admin"),
        ("GET", "admin/squads"): (wrap("api_admin_squads"), "admin"),
        ("GET", "admin/keys"): (h_keys_list, "admin"),
        ("POST", "admin/keys/create"): (h_keys_create, "admin"),
        ("POST", "admin/keys/revoke"): (h_keys_revoke, "admin"),
        ("POST", "admin/keys/regenerate"): (h_keys_regen, "admin"),
        ("POST", "admin/keys/delete"): (h_keys_delete, "admin"),
    }

    # ---------- CORS ----------
    def _finish(request, resp, key_rec):
        origin = (request.headers.get("Origin") or "").strip()
        allowed = (key_rec or {}).get("allowed_origins") or []
        if allowed and origin:
            if origin.rstrip("/") not in allowed:
                return J({"ok": False, "code": "origin_not_allowed",
                          "error": "This API key is locked to specific website origins."}, status=403)
            resp.headers["Access-Control-Allow-Origin"] = origin
            try:
                resp.headers["Vary"] = "Origin"
            except Exception:
                pass
        else:
            resp.headers["Access-Control-Allow-Origin"] = "*"
        resp.headers["Access-Control-Allow-Headers"] = "Content-Type, X-API-Key"
        resp.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
        resp.headers["Cache-Control"] = "no-store"
        return resp

    async def preflight(request):
        resp = aiohttp.web.Response(status=204)
        resp.headers["Access-Control-Allow-Origin"] = request.headers.get("Origin") or "*"
        resp.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
        resp.headers["Access-Control-Allow-Headers"] = "Content-Type, X-API-Key"
        resp.headers["Access-Control-Max-Age"] = "86400"
        resp.headers["Vary"] = "Origin"
        return resp

    # ---------- main dispatcher ----------
    async def dispatch(request):
        tail = request.match_info.get("tail", "").strip("/")
        method = request.method.upper()
        lookup_method = "GET" if method == "HEAD" else method
        entry = ROUTES.get((lookup_method, tail))
        if entry is None:
            if any(t == tail for (_, t) in ROUTES.keys()):
                return _finish(request, err("method_not_allowed",
                                            f"{method} is not allowed for /api/v1/{tail}", 405), None)
            return _finish(request, err("not_found",
                                        f"Unknown endpoint: {method} /api/v1/{tail}", 404), None)

        handler, scope = entry
        session = None
        key_rec = None

        if scope != "public":
            plain = (request.headers.get("X-API-Key")
                     or request.query.get("api_key")
                     or "").strip()
            if not plain:
                return _finish(request, err("unauthorized",
                                            "Missing API key. Send header  X-API-Key: <your key>", 401), None)
            key_rec = store.verify(plain)
            if not key_rec:
                return _finish(request, err("unauthorized",
                                            "Invalid, revoked or expired API key.", 401), None)
            if not limiter.allow(key_rec["id"]):
                r = err("rate_limited", "Too many requests. Slow down and retry in a minute.", 429)
                r.headers["Retry-After"] = "60"
                return _finish(request, r, key_rec)
            users = ctx["load_users"]()
            owner = str(key_rec.get("owner", "")).lower()
            user_rec = users.get(owner)
            if not user_rec:
                return _finish(request, err("unauthorized",
                                            "The user that owns this API key no longer exists.", 401), key_rec)
            session = {
                "username": owner,
                "is_admin": bool(user_rec.get("is_admin", False)),
                "created": time.time(),
            }
            if scope == "admin" and not session["is_admin"]:
                return _finish(request, err("forbidden",
                                            "This endpoint requires an admin API key.", 403), key_rec)
            try:
                store.touch(key_rec["id"], request.remote or "")
            except Exception:
                pass

        try:
            status, payload = await handler(request, session, key_rec)
        except Exception as exc:
            return _finish(request, err("server_error", f"Server error: {exc}", 500), key_rec)

        resp = J(payload, status=status)
        return _finish(request, resp, key_rec)

    # ---------- register routes ----------
    app.router.add_route("OPTIONS", "/api/v1", preflight)
    app.router.add_route("OPTIONS", "/api/v1/{tail:.*}", preflight)
    app.router.add_route("*", "/api/v1", dispatch)
    app.router.add_route("*", "/api/v1/{tail:.*}", dispatch)

    return store
