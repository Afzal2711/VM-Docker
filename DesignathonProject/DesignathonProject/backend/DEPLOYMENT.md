# Render deployment notes

For the 512 MB Render instance, set these backend environment variables:

- `CORS_ORIGINS=https://<your-frontend-service>.onrender.com` using the exact frontend site origin (no trailing slash). The default only allows local development origins.
- `USE_CLOUD_EMBED=true` to use Gemini embeddings and avoid loading the local PyTorch/SentenceTransformer model.
- `GEMINI_API_KEY` to a Gemini API key. The key is used for both text generation and embeddings.
- `CIRCULAR_MONITOR_ENABLED=false` to keep the Playwright-based SEBI/RBI circular collection pipeline disabled.
- `EXTRACTION_CONCURRENCY=1` if background circular or gap-analysis processing still exceeds the memory limit.

Render provides `RENDER_EXTERNAL_HOSTNAME` for the backend service; the API adds that hostname to its allowed-host list automatically. If configuring hosts manually, include `aegis-docker.onrender.com` in `ALLOWED_HOSTS`.

For the frontend Render service, set the build environment variable `VITE_API_BASE_URL=https://aegis-docker.onrender.com` and redeploy so Vite rebuilds the frontend with the backend URL. That URL is also the production fallback if the variable is omitted. Set the Render health check path to `/api/health`.

`USE_CLOUD_EMBED` defaults to `false` to preserve local development behavior. Set it to `false` to use the local model at `EMBED_MODEL_PATH` (default: `../Embedding_model`).

Switching embedding providers changes vector meaning. Re-embed existing graph data after switching providers: sign in as an administrator and call `POST /api/graph/ingest?reset=true&embed=true`. This replaces the existing graph using the extracted graph file and the currently configured embedding provider.
