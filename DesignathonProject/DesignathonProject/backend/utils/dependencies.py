"""FastAPI dependencies that hand out the clients created at application startup."""

from fastapi import Request

from utils.embedding_model import EmbeddingModel
from utils.llm import GeminiLLM


def get_llm_dep(request: Request) -> GeminiLLM:
    return request.app.state.llm


def get_embedder_dep(request: Request) -> EmbeddingModel:
    return request.app.state.embedder
