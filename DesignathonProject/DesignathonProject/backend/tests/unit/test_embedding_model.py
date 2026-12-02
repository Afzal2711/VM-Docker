import asyncio
import sys
from types import SimpleNamespace

import pytest

from utils.embedding_model import (
    EMBEDDING_DIMENSION,
    GEMINI_EMBEDDING_MODEL,
    MAX_EMBEDDING_BATCH_SIZE,
    EmbeddingModel,
)


class FakeModels:
    def __init__(self):
        self.calls = []

    async def embed_content(self, *, model, contents, config):
        self.calls.append((model, contents, config))
        return SimpleNamespace(
            embeddings=[
                SimpleNamespace(values=[float(len(text))] * EMBEDDING_DIMENSION)
                for text in contents
            ]
        )


class FakeClient:
    def __init__(self):
        self.aio = SimpleNamespace(models=FakeModels(), aclose=self._aclose)
        self.closed = False

    async def _aclose(self):
        self.closed = True

    def close(self):
        self.closed = True


def test_cloud_embeddings_are_batched_and_keep_input_order():
    model = EmbeddingModel("unused", use_cloud=True, api_key="test-key")
    client = FakeClient()
    model._client = client
    texts = [f"text-{index}" for index in range(MAX_EMBEDDING_BATCH_SIZE + 1)]

    vectors = asyncio.run(model.aembed(texts))

    assert len(client.aio.models.calls) == 2
    assert all(call[0] == GEMINI_EMBEDDING_MODEL for call in client.aio.models.calls)
    assert [len(call[1]) for call in client.aio.models.calls] == [MAX_EMBEDDING_BATCH_SIZE, 1]
    assert len(vectors) == len(texts)
    assert [vector[0] for vector in vectors] == [float(len(text)) for text in texts]
    assert all(len(vector) == EMBEDDING_DIMENSION for vector in vectors)


def test_cloud_embeddings_require_api_key():
    model = EmbeddingModel("unused", use_cloud=True, api_key="")

    with pytest.raises(RuntimeError, match="requires GEMINI_API_KEY"):
        asyncio.run(model.aembed(["text"]))


def test_cloud_warmup_does_not_make_an_embedding_request():
    model = EmbeddingModel("unused", use_cloud=True, api_key="test-key")

    asyncio.run(model.warmup())

    assert model._client is None


def test_cloud_client_is_closed():
    model = EmbeddingModel("unused", use_cloud=True, api_key="test-key")
    client = FakeClient()
    model._client = client

    asyncio.run(model.aclose())

    assert client.closed
    assert model._client is None


def test_local_embeddings_load_the_model_lazily_and_use_small_batches(monkeypatch):
    class FakeVector:
        def tolist(self):
            return [0.25] * EMBEDDING_DIMENSION

    class FakeSentenceTransformer:
        def __init__(self, path, *, device):
            assert path == "local-model"
            assert device == "cpu"
            self.options = None

        def get_embedding_dimension(self):
            return EMBEDDING_DIMENSION

        def encode(self, texts, **options):
            self.options = options
            return [FakeVector() for _ in texts]

    monkeypatch.setitem(
        sys.modules,
        "sentence_transformers",
        SimpleNamespace(SentenceTransformer=FakeSentenceTransformer),
    )
    model = EmbeddingModel("local-model", use_cloud=False, api_key="")

    assert model._model is None
    vectors = model.embed(["first", "second"])

    assert len(vectors) == 2
    assert model.model.options["batch_size"] == 16
    assert model.dimension == EMBEDDING_DIMENSION
