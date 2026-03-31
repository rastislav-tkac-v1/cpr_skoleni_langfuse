"""
RAG Application - Interactive Q&A
===================================

Run with:  python -m 07_rag_app

On startup, loads the knowledge base, generates embeddings, and builds
the vector store.  Then enters an interactive loop where you can ask
questions and get answers with source citations.

Type "exit" to quit.
"""

import os
import sys

# Ensure examples/python is on the path for shared imports
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from shared.config import config
from langfuse import get_client

from .document_loader import load_documents
from .vector_store import InMemoryVectorStore
from .rag_pipeline import run_rag_pipeline


def main():
    print("=== 07 RAG Application ===\n")

    # Step 1: Load documents
    print("Loading knowledge base...")
    documents = load_documents()

    # Step 2: Build vector store with embeddings
    print("\nBuilding vector store...")
    vector_store = InMemoryVectorStore()
    vector_store.embed_documents(documents)

    print(f"\nReady! {len(documents)} documents indexed.")
    print("Type your question (or 'exit' to quit).\n")

    # Step 3: Interactive Q&A loop
    while True:
        try:
            query = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nExiting...")
            break

        if not query:
            continue
        if query.lower() in ("exit", "quit", "q"):
            break

        result = run_rag_pipeline(query, vector_store)

        print(f"\nAssistant: {result['answer']}")
        print("\nSources:")
        for src in result["sources"]:
            print(f"  - [{src['id']}] {src['title']} (similarity: {src['score']:.4f})")
        print()

    # ------------------------------------------------------------------
    # Flush Langfuse on exit to ensure all pending traces are sent.
    # ------------------------------------------------------------------
    print("Flushing Langfuse traces...")
    get_client().flush()
    print("Done.")


if __name__ == "__main__":
    main()
