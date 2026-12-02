"""Shared local or Gemini embedding client."""

import asyncio
import logging
import threading
from functools import lru_cache

from config import settings

logger = logging.getLogger(__name__)

GEMINI_EMBEDDING_MODEL = "gemini-embedding-001"
EMBEDDING_DIMENSION = 384
MAX_EMBEDDING_BATCH_SIZE = 100
LOCAL_BATCH_SIZE = 16


class EmbeddingModel:
    def __init__(self, model_path: str, use_cloud: bool | None = None, api_key: str | None = None):
        self.model_path = model_path
        self.use_cloud = settings.use_cloud_embed if use_cloud is None else use_cloud
        self.api_key = settings.gemini_api_key if api_key is None else api_key
        self._model = None
        self._client = None
        self._lock = threading.Lock()

    @property
    def model(self):
        if self.use_cloud:
            raise RuntimeError("The local embedding model is unavailable when USE_CLOUD_EMBED=true")
        if self._model is None:
            with self._lock:
                if self._model is None:
                    from sentence_transformers import SentenceTransformer

                    logger.info("Loading embedding model from %s", self.model_path)
                    self._model = SentenceTransformer(self.model_path, device="cpu")
        return self._model

    @property
    def dimension(self) -> int:
        if self.use_cloud:
            return EMBEDDING_DIMENSION
        return self.model.get_embedding_dimension()

    def embed(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        if self.use_cloud:
            return self._embed_cloud_sync(texts)
        vectors = self.model.encode(
            texts,
            batch_size=LOCAL_BATCH_SIZE,
            normalize_embeddings=True,
            show_progress_bar=False,
        )
        return [vector.tolist() for vector in vectors]

    def embed_one(self, text: str) -> list[float]:
        return self.embed([text])[0]

    async def aembed(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        if self.use_cloud:
            return await self._embed_cloud_async(texts)
        return await asyncio.to_thread(self.embed, texts)

    async def warmup(self) -> None:
        if not self.use_cloud:
            await asyncio.to_thread(self.embed, ["warmup"])

    def _get_cloud_client(self):
        if not self.api_key:
            raise RuntimeError("USE_CLOUD_EMBED=true requires GEMINI_API_KEY")
        if self._client is None:
            with self._lock:
                if self._client is None:
                    from google import genai

                    self._client = genai.Client(api_key=self.api_key)
        return self._client

    @staticmethod
    def _cloud_config():
        from google.genai import types

        return types.EmbedContentConfig(
            task_type="SEMANTIC_SIMILARITY",
            output_dimensionality=EMBEDDING_DIMENSION,
        )

    @staticmethod
    def _read_vectors(response, expected_count: int) -> list[list[float]]:
        embeddings = response.embeddings
        if embeddings is None or len(embeddings) != expected_count:
            raise RuntimeError("Gemini returned an unexpected number of embeddings")
        vectors = []
        for embedding in embeddings:
            values = embedding.values
            if values is None or len(values) != EMBEDDING_DIMENSION:
                raise RuntimeError("Gemini returned an embedding with an unexpected dimension")
            vectors.append(list(values))
        return vectors

    def _embed_cloud_sync(self, texts: list[str]) -> list[list[float]]:
        client = self._get_cloud_client()
        config = self._cloud_config()
        vectors = []
        for start in range(0, len(texts), MAX_EMBEDDING_BATCH_SIZE):
            batch = texts[start:start + MAX_EMBEDDING_BATCH_SIZE]
            response = client.models.embed_content(
                model=GEMINI_EMBEDDING_MODEL,
                contents=batch,
                config=config,
            )
            vectors.extend(self._read_vectors(response, len(batch)))
        return vectors

    async def _embed_cloud_async(self, texts: list[str]) -> list[list[float]]:
        client = self._get_cloud_client()
        config = self._cloud_config()
        vectors = []
        for start in range(0, len(texts), MAX_EMBEDDING_BATCH_SIZE):
            batch = texts[start:start + MAX_EMBEDDING_BATCH_SIZE]
            response = await client.aio.models.embed_content(
                model=GEMINI_EMBEDDING_MODEL,
                contents=batch,
                config=config,
            )
            vectors.extend(self._read_vectors(response, len(batch)))
        return vectors

    async def aclose(self) -> None:
        client = self._client
        if client is not None:
            await client.aio.aclose()
            client.close()
            self._client = None


@lru_cache(maxsize=1)
def get_embedding_model() -> EmbeddingModel:
    return EmbeddingModel(settings.embed_model_path, settings.use_cloud_embed, settings.gemini_api_key)
