"""
07_rag_app - A complete RAG application with Langfuse tracing.

Components:
- document_loader: loads knowledge base documents from JSON
- vector_store: in-memory vector store with cosine similarity search
- rag_pipeline: traced RAG pipeline (retrieve -> augment -> generate)
"""

from .document_loader import load_documents
from .vector_store import InMemoryVectorStore
from .rag_pipeline import run_rag_pipeline

__all__ = ["load_documents", "InMemoryVectorStore", "run_rag_pipeline"]
