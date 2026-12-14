# Railway deployment

This project includes `railway.json`, `Procfile`, and a Python 3.11 version hint.
Railway reads the start command from `railway.json` and binds the web server to
`0.0.0.0:$PORT` automatically.

## Deploy
1. Extract this ZIP and upload the CONTENTS (not the enclosing ZIP folder) to the root of a GitHub repository.
2. In Railway, create a project using **Deploy from GitHub Repo** and select that repository.
3. In the Railway service, open **Variables** and add:
   - `ADMIN_PASSWORD` = `shabab123###`
   - `DATA_DIR` = `/data`
   Railway supplies `PORT` automatically; do not set it manually for production.
4. In the service, open **Volumes**, create a volume, and set its mount path to `/data`.
5. Redeploy the service. Check the deployment logs for startup errors.

## Persistent storage note
The app stores accounts, users, credits, notices, coupons, teams, caches, and the
non-repeating cosmetic assignment counter under `DATA_DIR`. A Railway Volume mounted
at `/data` is required to preserve those files across redeploys/restarts. The ZIP
cannot create a Volume inside your Railway account automatically.

## Security
The requested admin password is supplied as a default in the app and shown above
for convenience. For a public deployment, use a strong private password and keep it
only in Railway Variables. Never commit a real `.env` file to GitHub.

## First-visit Telegram community gate
The website shows a welcome page to a browser on its first visit. The visitor can open https://t.me/CDXGamerCommunity and then press Continue. A cookie remembers the choice for one year. This is a visit prompt only; it does not verify channel membership.
