# Railway deployment guide

## Deploy
1. Unzip `CDX-Glory-Railway.zip` and push the **contents of `glory-main/`** to a GitHub repository (or use Railway's ZIP/GitHub deployment flow).
2. In Railway, create a project → **Deploy from GitHub repo** and select the repository.
3. Railway detects `Procfile`; the web process binds to `0.0.0.0:$PORT`.
4. Set variables in Railway → Service → Variables:
   - `ADMIN_PASSWORD`: a strong, unique admin password (required for admin login).
   - `DATA_DIR`: `/data` if you attach a Railway Volume at `/data` (recommended for persistent JSON data); otherwise omit.
   - `PORT` is supplied by Railway. Do not hard-code it.
5. For persistence, add a Railway Volume mounted at `/data` and set `DATA_DIR=/data`. Ensure the service can write to that mount. App-owned JSON files are otherwise ephemeral across redeploys.
6. Deploy, wait for the health check, then open the generated Railway domain. Admin panel is `/admin-panel`; API docs are in `API-DOCS.md`.

## Notes
- Keep secrets out of source control; rotate any credentials that were previously committed.
- `requirements.txt` is installed during build. Review service logs for dependency or startup errors.
- API key administration is available in the admin panel; the plaintext key is shown only once.
- This package does not automatically create a Railway project or set its environment variables.
