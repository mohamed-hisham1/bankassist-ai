import hashlib 
import math 
import re 
from typing import protocol 

from app.core.config import settings

class embedder(protocol):
    """interface for components that convert text into embedding vector."""

    model_name: str 

    def embed_documents(self, texts: list[str]) -> list[list[float]]: ...

    def embed_query(self,text:str) -> list[float]: ...


class GeminiEmbedder:
    """Generates embeddings using Gemini via LangChain."""

    def __init__(self,documents_client=None,query_client=None):
        if documents_client is None or query_client is None:
            from langchain_google_genai import GoogleGenerativeAIEmbeddings
            def make(task_type:str):
                return GoogleGenerativeAIEmbeddings(
                    model=settings.embedding_model,
                    google_api_key=settings.llm_api_key,
                    task_type=task_type,
                    output_dimensionality=settings.embedding_dimensions,
                )

            documents_client=make("RETRIEVAL_DOCUMENT")
            query_client = make("RETRIEVAL_QUERY")

        self.model_name = settings.embedding_model
        self._documents = documents_client
        self._query = query_client


    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return self._documents.embed_documents(texts)

    def embed_query(self,text:str) -> list[float]:
        return self._query.embed_query(text)


import hashlib
import math
import re
from typing import Protocol

from app.core.config import settings


class Embedder(Protocol):
    """Interface for components that convert text into embedding vectors."""

    model_name: str

    def embed_documents(self, texts: list[str]) -> list[list[float]]: ...

    def embed_query(self, text: str) -> list[float]: ...


class GeminiEmbedder:
    """Generates embeddings using Gemini via LangChain."""

    def __init__(self, documents_client=None, query_client=None):
        if documents_client is None or query_client is None:
            from langchain_google_genai import GoogleGenerativeAIEmbeddings

            def make(task_type: str):
                return GoogleGenerativeAIEmbeddings(
                    model=settings.embedding_model,
                    google_api_key=settings.llm_api_key,
                    task_type=task_type,
                    output_dimensionality=settings.embedding_dimensions,
                )

            documents_client = make("RETRIEVAL_DOCUMENT")
            query_client = make("RETRIEVAL_QUERY")
        self.model_name = settings.embedding_model
        self._documents = documents_client
        self._query = query_client

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return self._documents.embed_documents(texts)

    def embed_query(self, text: str) -> list[float]:
        return self._query.embed_query(text)


class FakeEmbedder:
    """Deterministic bag-of-words embedder for offline tests."""

    model_name = "fake-embedder"

    def __init__(self, dimensions: int | None = None):
        self._dimensions = dimensions or settings.embedding_dimensions

    def _embed(self, text: str) -> list[float]:
        vector = [0.0] * self._dimensions
        for word in re.findall(r"\w+", text.lower()):
            slot = int(hashlib.md5(word.encode("utf-8")).hexdigest(), 16) % self._dimensions
            vector[slot] += 1.0
        length = math.sqrt(sum(v * v for v in vector)) or 1.0
        return [v / length for v in vector]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._embed(t) for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._embed(text)
    