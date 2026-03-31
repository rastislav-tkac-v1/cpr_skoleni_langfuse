"""
Shared configuration for Langfuse training examples.

Loads environment variables from ../../.env (relative to examples/python/)
and provides pre-configured clients for Langfuse and Azure OpenAI.
"""

import os
from pathlib import Path

from dotenv import load_dotenv

# Load .env from the repository root (two levels up from examples/python/)
_env_path = Path(__file__).resolve().parent.parent.parent.parent / ".env"
load_dotenv(_env_path)

# ---------------------------------------------------------------------------
# Configuration dictionary with all relevant environment variables
# ---------------------------------------------------------------------------
# ---------------------------------------------------------------------------
# Normalize LANGFUSE_HOST: the Langfuse UI copies "LANGFUSE_BASE_URL" but
# the Python SDK reads "LANGFUSE_HOST".  Accept either.
# ---------------------------------------------------------------------------
_langfuse_host = (
    os.environ.get("LANGFUSE_HOST")
    or os.environ.get("LANGFUSE_BASE_URL")
    or "http://localhost:3000"
)
# Ensure LANGFUSE_HOST is set for the drop-in openai wrapper which reads
# it directly from the environment.
os.environ["LANGFUSE_HOST"] = _langfuse_host

config = {
    # Azure OpenAI
    "azure_openai_endpoint": os.environ.get("AZURE_OPENAI_ENDPOINT", ""),
    "azure_openai_api_key": os.environ.get("AZURE_OPENAI_API_KEY", ""),
    "azure_openai_deployment": os.environ.get("AZURE_OPENAI_DEPLOYMENT_NAME", "gpt-4o"),
    "azure_openai_embedding_deployment": os.environ.get(
        "AZURE_OPENAI_EMBEDDING_DEPLOYMENT_NAME", "text-embedding-3-small"
    ),
    "azure_openai_api_version": os.environ.get(
        "AZURE_OPENAI_API_VERSION", "2024-12-01-preview"
    ),
    # Langfuse
    "langfuse_host": _langfuse_host,
    "langfuse_public_key": os.environ.get("LANGFUSE_PUBLIC_KEY", ""),
    "langfuse_secret_key": os.environ.get("LANGFUSE_SECRET_KEY", ""),
}


def get_langfuse_client():
    """Return a configured Langfuse client instance."""
    from langfuse import Langfuse

    return Langfuse(
        host=config["langfuse_host"],
        public_key=config["langfuse_public_key"],
        secret_key=config["langfuse_secret_key"],
    )


def get_openai_client():
    """Return a standard Azure OpenAI client (openai SDK)."""
    from openai import AzureOpenAI

    return AzureOpenAI(
        azure_endpoint=config["azure_openai_endpoint"],
        api_key=config["azure_openai_api_key"],
        api_version=config["azure_openai_api_version"],
    )


def get_langfuse_openai_client():
    """
    Return an Azure OpenAI client wrapped with langfuse.openai for
    *automatic* tracing of every completion call.

    This uses the langfuse drop-in replacement for the openai SDK.
    """
    from langfuse.openai import AzureOpenAI

    return AzureOpenAI(
        azure_endpoint=config["azure_openai_endpoint"],
        api_key=config["azure_openai_api_key"],
        api_version=config["azure_openai_api_version"],
    )
