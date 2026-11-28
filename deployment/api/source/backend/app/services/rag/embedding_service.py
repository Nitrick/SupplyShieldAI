import httpx

from app.core.config import settings


class EmbeddingService:

    def __init__(self):
        self.base_url = settings.ollama_base_url.rstrip("/")
        self.model = settings.embedding_model
        self.embedding_dimension = None

    def embed_texts(self, texts: list[str]) -> list[list[float]]:

        if not texts:
            return []

        if any(not text.strip() for text in texts):
            raise ValueError("Embedding input cannot contain empty text.")

        payload = {
            "model": self.model,
            "input": texts,
        }

        try:
            response = httpx.post(
                f"{self.base_url}/api/embed",
                json=payload,
                timeout=120.0,
            )

            response.raise_for_status()

        except httpx.HTTPError as exc:
            raise RuntimeError(
                f"Unable to generate embeddings using Ollama: {exc}"
            ) from exc

        result = response.json()
        embeddings = result.get("embeddings")

        if not isinstance(embeddings, list):
            raise RuntimeError("Ollama returned an invalid embedding response.")

        if len(embeddings) != len(texts):
            raise RuntimeError(
                "Embedding count does not match input text count."
            )

        dimensions = set()

        for embedding in embeddings:

            if not isinstance(embedding, list) or not embedding:
                raise RuntimeError("Ollama returned an empty embedding.")

            if not all(
                isinstance(value, (int, float))
                for value in embedding
            ):
                raise RuntimeError("Embedding contains invalid values.")

            dimensions.add(len(embedding))

        if len(dimensions) != 1:
            raise RuntimeError("Embedding dimensions are inconsistent.")

        actual_dimension = dimensions.pop()

        if self.embedding_dimension is None:
            self.embedding_dimension = actual_dimension

        elif self.embedding_dimension != actual_dimension:
            raise RuntimeError(
                "Embedding dimension changed unexpectedly."
            )

        return embeddings

    def embed_query(self, text: str) -> list[float]:

        embeddings = self.embed_texts([text])

        return embeddings[0]