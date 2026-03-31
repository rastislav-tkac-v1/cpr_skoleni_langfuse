"""
Example 01 - Basic Tracing with langfuse.openai drop-in replacement
====================================================================

This example demonstrates the simplest way to get Langfuse tracing:
replace `from openai import AzureOpenAI` with `from langfuse.openai import AzureOpenAI`.

Every chat completion call is automatically traced in Langfuse -- no decorators
or manual span creation required.
"""

import os
import sys

# -- path setup so we can import shared.config ---------------------
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from shared.config import config

# ------------------------------------------------------------------
# KEY POINT: import AzureOpenAI from langfuse.openai instead of openai.
# This is the "drop-in replacement" approach -- the client behaves
# identically but every request is automatically sent to Langfuse.
# ------------------------------------------------------------------
from langfuse.openai import AzureOpenAI

# Create the Azure OpenAI client (same parameters as the standard SDK)
client = AzureOpenAI(
    azure_endpoint=config["azure_openai_endpoint"],
    api_key=config["azure_openai_api_key"],
    api_version=config["azure_openai_api_version"],
)


def main():
    print("=== 01 Basic Tracing (langfuse.openai drop-in) ===\n")

    # A simple chat completion -- Langfuse traces this automatically.
    response = client.chat.completions.create(
        model=config["azure_openai_deployment"],  # Azure deployment name
        messages=[
            {
                "role": "system",
                "content": "You are a helpful assistant that answers concisely.",
            },
            {
                "role": "user",
                "content": "What are the three main benefits of observability in LLM applications?",
            },
        ],
        temperature=0.7,
        max_completion_tokens=300,
    )

    answer = response.choices[0].message.content
    print(f"Response:\n{answer}\n")

    # ------------------------------------------------------------------
    # IMPORTANT: flush the Langfuse client so that all pending traces
    # are sent before the script exits.
    # ------------------------------------------------------------------
    from langfuse import Langfuse

    langfuse = Langfuse()
    langfuse.flush()

    print("Trace sent to Langfuse. Check the dashboard at", config["langfuse_host"])


if __name__ == "__main__":
    main()
