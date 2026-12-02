# Render deployment notes

For the 512 MB Render instance, set these backend environment variables:

- `USE_CLOUD_EMBED=true` to use Gemini embeddings and avoid loading the local PyTorch/SentenceTransformer model.
- `GEMINI_API_KEY` to a Gemini API key. The key is used for both text generation and embeddings.
- `CIRCULAR_MONITOR_ENABLED=false` to keep the Playwright-based SEBI/RBI circular collection pipeline disabled.
- `EXTRACTION_CONCURRENCY=1` if background circular or gap-analysis processing still exceeds the memory limit.

`USE_CLOUD_EMBED` defaults to `false` to preserve local development behavior. Set it to `false` to use the local model at `EMBED_MODEL_PATH` (default: `../Embedding_model`).

Switching embedding providers changes vector meaning. Re-embed existing graph data after switching providers: sign in as an administrator and call `POST /api/graph/ingest?reset=true&embed=true`. This replaces the existing graph using the extracted graph file and the currently configured embedding provider.
