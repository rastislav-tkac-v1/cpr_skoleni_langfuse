"""
RAG pipeline with full Langfuse tracing via @observe.

Trace tree:
  run_rag_pipeline (trace)
   +-- retrieve (span) - vector similarity search
   +-- augment_prompt (span) - builds messages with context
   +-- generate_answer (span / generation) - calls Azure OpenAI
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from shared.config import config, get_openai_client
from langfuse import observe, get_client

from .vector_store import InMemoryVectorStore

client = get_openai_client()


@observe()
def retrieve(query: str, vector_store: InMemoryVectorStore, top_k: int = 3) -> list[dict]:
    """
    Retrieve the most relevant documents for the query.
    Adds retrieved doc IDs and scores as Langfuse metadata.
    """
    results = vector_store.search(query, top_k=top_k)

    # ------------------------------------------------------------------
    # Record retrieval metadata in Langfuse so you can inspect what was
    # retrieved and how relevant it was.
    # ------------------------------------------------------------------
    get_client().update_current_span(
        input=query,
        output=[{"id": r["id"], "title": r["title"], "score": r["score"]} for r in results],
        metadata={
            "top_k": top_k,
            "doc_ids": [r["id"] for r in results],
            "scores": [round(r["score"], 4) for r in results],
        },
    )

    return results


@observe()
def augment_prompt(query: str, retrieved_docs: list[dict]) -> list[dict]:
    """
    Build the chat messages with retrieved context injected.
    Returns a list of message dicts ready for the chat completion API.
    """

    # Format retrieved documents as context
    context_parts = []
    for doc in retrieved_docs:
        context_parts.append(
            f"[{doc['id']}] {doc['title']} (category: {doc['category']}):\n{doc['content']}"
        )
    context = "\n\n---\n\n".join(context_parts)

    messages = [
        {
            "role": "system",
            "content": (
                "You are a helpful assistant for AcmeCorp employees. "
                "Answer the question using ONLY the provided context. "
                "Cite the document ID (e.g., [doc-001]) when referencing information. "
                "If the context doesn't contain the answer, say so.\n\n"
                f"Context:\n{context}"
            ),
        },
        {"role": "user", "content": query},
    ]

    get_client().update_current_span(
        input={"query": query, "num_docs": len(retrieved_docs)},
        output={"num_messages": len(messages), "context_length": len(context)},
        metadata={
            "doc_ids_in_context": [d["id"] for d in retrieved_docs],
        },
    )

    return messages


@observe()
def generate_answer(augmented_messages: list[dict]) -> str:
    """
    Call Azure OpenAI with the augmented messages and return the answer.
    """
    response = client.chat.completions.create(
        model=config["azure_openai_deployment"],
        messages=augmented_messages,
        temperature=0.3,
        max_completion_tokens=500,
    )

    answer = response.choices[0].message.content

    get_client().update_current_span(
        output=answer,
        metadata={
            "model": config["azure_openai_deployment"],
            "tokens_used": response.usage.total_tokens if response.usage else None,
        },
    )

    return answer


@observe()
def run_rag_pipeline(query: str, vector_store: InMemoryVectorStore) -> dict:
    """
    Full RAG pipeline: retrieve -> augment -> generate.

    Returns a dict with 'answer' and 'sources' (retrieved documents).
    """

    get_client().update_current_trace(
        tags=["rag-pipeline"],
        metadata={"query": query},
    )

    # Step 1: Retrieve relevant documents
    retrieved_docs = retrieve(query, vector_store)

    # Step 2: Build augmented prompt with context
    messages = augment_prompt(query, retrieved_docs)

    # Step 3: Generate answer
    answer = generate_answer(messages)

    sources = [
        {"id": d["id"], "title": d["title"], "score": round(d["score"], 4)}
        for d in retrieved_docs
    ]

    return {"answer": answer, "sources": sources}
