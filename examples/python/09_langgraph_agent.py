"""
Example 09 - LangGraph Agent with Langfuse Tracing
=====================================================

Creates a LangGraph agent with a search_knowledge_base tool. The agent
decides when to search the vector store and when to answer directly.

Uses LangChain's CallbackHandler for Langfuse tracing, producing a full
trace tree: agent reasoning -> tool calls -> final answer.

Interactive Q&A loop -- type "exit" to quit.
"""

import os
import sys
from typing import Annotated

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from shared.config import config

# LangChain / LangGraph imports
from langchain_openai import AzureChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.tools import tool
from langgraph.prebuilt import create_react_agent

# ------------------------------------------------------------------
# Langfuse callback handler for LangChain/LangGraph integration.
# This automatically traces all LangChain operations in Langfuse.
# ------------------------------------------------------------------
from langfuse import get_client
from langfuse.langchain import CallbackHandler as LangfuseCallbackHandler

# Import RAG vector store components
import importlib
_doc_loader = importlib.import_module("07_rag_app.document_loader")
_vs_module = importlib.import_module("07_rag_app.vector_store")

# Global vector store (initialized in main)
_vector_store: _vs_module.InMemoryVectorStore | None = None


# ------------------------------------------------------------------
# Define the tool the agent can use
# ------------------------------------------------------------------
@tool
def search_knowledge_base(query: str) -> str:
    """
    Search the AcmeCorp knowledge base for information relevant to the query.
    Returns the top 3 most relevant documents with their content.
    Use this tool when the user asks about company policies, procedures,
    products, or any internal information.
    """
    if _vector_store is None:
        return "Knowledge base not initialized."

    results = _vector_store.search(query, top_k=3)

    formatted = []
    for doc in results:
        formatted.append(
            f"[{doc['id']}] {doc['title']} (similarity: {doc['score']:.4f}):\n"
            f"{doc['content']}"
        )

    return "\n\n---\n\n".join(formatted)


def create_agent():
    """Create the LangGraph ReAct agent with Azure OpenAI and the KB tool."""

    # ------------------------------------------------------------------
    # Use AzureChatOpenAI from langchain-openai for LangChain/LangGraph
    # compatibility.
    # ------------------------------------------------------------------
    llm = AzureChatOpenAI(
        azure_deployment=config["azure_openai_deployment"],
        azure_endpoint=config["azure_openai_endpoint"],
        api_key=config["azure_openai_api_key"],
        api_version=config["azure_openai_api_version"],
        temperature=0.3,
    )

    # System message for the agent
    system_message = SystemMessage(content=(
        "You are a helpful assistant for AcmeCorp employees. "
        "You have access to a knowledge base search tool. "
        "Use it to look up company policies, procedures, product info, and other internal knowledge. "
        "Always cite document IDs (e.g., [doc-001]) when referencing information from the knowledge base. "
        "If you cannot find the answer in the knowledge base, say so honestly. "
        "Be concise and helpful."
    ))

    # ------------------------------------------------------------------
    # Create a ReAct agent using LangGraph's prebuilt helper.
    # The agent will reason about when to use tools and when to respond.
    # ------------------------------------------------------------------
    tools = [search_knowledge_base]
    agent = create_react_agent(
        model=llm,
        tools=tools,
        prompt=system_message,
    )

    return agent


def create_langfuse_handler() -> LangfuseCallbackHandler:
    """
    Create a Langfuse callback handler for LangChain/LangGraph tracing.

    This handler automatically captures:
    - Agent reasoning steps
    - Tool calls and results
    - LLM generations
    - The full trace tree
    """
    # In langfuse v3, the callback handler reads LANGFUSE_PUBLIC_KEY,
    # LANGFUSE_SECRET_KEY, and LANGFUSE_BASE_URL from env vars automatically.
    return LangfuseCallbackHandler()


def main():
    global _vector_store

    print("=== 09 LangGraph Agent with Langfuse Tracing ===\n")

    # Step 1: Initialize the knowledge base
    print("Loading knowledge base...")
    documents = _doc_loader.load_documents()

    print("Building vector store...")
    _vector_store = _vs_module.InMemoryVectorStore()
    _vector_store.embed_documents(documents)

    # Step 2: Create the agent
    print("Creating agent...")
    agent = create_agent()

    print(f"\nReady! The agent can search {len(documents)} documents.")
    print("Type your question (or 'exit' to quit).\n")

    # Step 3: Interactive Q&A loop
    turn = 0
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

        turn += 1

        # ------------------------------------------------------------------
        # Create a fresh Langfuse handler for each conversation turn.
        # This ensures each question gets its own trace in Langfuse.
        # Pass it via the config dict to the agent invocation.
        # ------------------------------------------------------------------
        langfuse_handler = create_langfuse_handler()

        # Invoke the agent
        result = agent.invoke(
            {"messages": [HumanMessage(content=query)]},
            config={"callbacks": [langfuse_handler]},
        )

        # Extract the final answer from the agent's message history
        final_message = result["messages"][-1]
        print(f"\nAssistant: {final_message.content}\n")

    # Flush to ensure all traces are sent
    get_client().flush()
    print("Done. Check Langfuse for agent trace trees showing reasoning and tool calls.")


if __name__ == "__main__":
    main()
