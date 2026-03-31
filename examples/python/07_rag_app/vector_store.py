"""
In-memory vector store for the RAG application.

Uses Azure OpenAI embeddings API (text-embedding-3-small) and numpy
for cosine similarity computation.
"""

import os
import sys

import numpy as np

# Ensure shared.config is importable
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from shared.config import config, get_openai_client


class InMemoryVectorStore:
    """
    Simple in-memory vector store that:
    - Generates embeddings via Azure OpenAI embeddings API
    - Stores documents with their embeddings
    - Searches using cosine similarity
    """

    def __init__(self):
        self.documents: list[dict] = []
        self.embeddings: np.ndarray | None = None
        self.client = get_openai_client()
        self.embedding_deployment = config["azure_openai_embedding_deployment"]

    def _get_embeddings(self, texts: list[str]) -> np.ndarray:
        """Generate embeddings for a list of texts using Azure OpenAI."""

        # The embeddings API accepts a list of texts and returns embeddings
        # in the same order.
        response = self.client.embeddings.create(
            model=self.embedding_deployment,
            input=texts,
        )

        vectors = [item.embedding for item in response.data]
        return np.array(vectors)

    def embed_documents(self, documents: list[dict]) -> None:
        """
        Generate embeddings for all documents and store them.

        Args:
            documents: list of dicts with at least 'content' and 'title' fields.
        """
        self.documents = documents

        # Combine title + content for richer embeddings
        texts = [f"{doc['title']}: {doc['content']}" for doc in documents]

        print(f"  Generating embeddings for {len(texts)} documents...")

        # Process in batches (Azure OpenAI has a limit per request)
        batch_size = 16
        all_embeddings = []

        for i in range(0, len(texts), batch_size):
            batch = texts[i : i + batch_size]
            batch_embeddings = self._get_embeddings(batch)
            all_embeddings.append(batch_embeddings)

        self.embeddings = np.vstack(all_embeddings)
        print(f"  Embeddings generated: shape {self.embeddings.shape}")

    def search(self, query: str, top_k: int = 3) -> list[dict]:
        """
        Search for documents most similar to the query.

        Args:
            query: search query string.
            top_k: number of results to return.

        Returns:
            List of dicts with document fields plus 'score' (cosine similarity).
        """
        if self.embeddings is None or len(self.documents) == 0:
            raise ValueError("No documents embedded. Call embed_documents() first.")

        # Embed the query
        query_embedding = self._get_embeddings([query])[0]

        # Compute cosine similarity between query and all documents
        # cosine_sim = (A . B) / (||A|| * ||B||)
        dot_products = self.embeddings @ query_embedding
        norms = np.linalg.norm(self.embeddings, axis=1) * np.linalg.norm(
            query_embedding
        )
        similarities = dot_products / norms

        # Get top-k indices
        top_indices = np.argsort(similarities)[::-1][:top_k]

        results = []
        for idx in top_indices:
            doc = self.documents[idx].copy()
            doc["score"] = float(similarities[idx])
            results.append(doc)

        return results
