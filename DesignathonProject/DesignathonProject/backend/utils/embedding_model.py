"""Local sentence-embedding model (all-MiniLM-L6-v2) shared across the application."""

import asyncio
import logging
import threading
from functools import lru_cache

from config import settings

logger = logging.getLogger(__name__)


class EmbeddingModel:
    def __init__(self, model_path: str):
        self.model_path = model_path
        self._model = None
        self._lock = threading.Lock()

    @property
    def model(self):
        if self._model is None:
            with self._lock:
                if self._model is None:
                    from sentence_transformers import SentenceTransformer

                    logger.info("Loading embedding model from %s", self.model_path)
                    self._model = SentenceTransformer(self.model_path)
        return self._model

    @property
    def dimension(self) -> int:
        return self.model.get_embedding_dimension()

    def embed(self, texts: list[str]) -> list[list[float]]:
        vectors = self.model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
        return [vector.tolist() for vector in vectors]

    def embed_one(self, text: str) -> list[float]:
        return self.embed([text])[0]

    async def aembed(self, texts: list[str]) -> list[list[float]]:
        return await asyncio.to_thread(self.embed, texts)

    async def warmup(self) -> None:
        await asyncio.to_thread(self.embed, ["warmup"])


@lru_cache(maxsize=1)
def get_embedding_model() -> EmbeddingModel:
    return EmbeddingModel(settings.embed_model_path)
