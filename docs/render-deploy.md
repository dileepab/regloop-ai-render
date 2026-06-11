# Render Deployment

This repo includes `render.yaml` for a Render Blueprint:

- `regloop-ai-web` — Next.js frontend
- `regloop-ai-api` — FastAPI backend
- `regloop-ai-db` — Render Postgres

## Deploy

1. Push this repository to GitHub.
2. In Render, choose **New > Blueprint** and select the repository.
3. Render will read `render.yaml` and show the two web services plus Postgres.
4. When prompted for `ANTHROPIC_API_KEY`, paste the disposable review key.
5. Deploy the Blueprint.

Render stores secrets as environment variables; do not commit API keys to the repo.

## Verify

After deploy:

1. Open `https://regloop-ai-web.onrender.com`.
2. Confirm the header shows live analysis when the key is configured.
3. Upload the files from `sample-inputs/`.
4. Run analysis.
5. Review at least one policy PR.
6. Open Audit and Export.

If Render appends a suffix to the service names because the names are already
taken, update `CORS_ORIGINS` on the API service to the actual frontend URL.

## Notes

The frontend proxies `/api/*` at runtime using `BACKEND_HOSTPORT`, which Render
injects from the backend service's private hostname and port. This avoids
hardcoding the public backend URL or baking a service URL into the Next.js build.
