"""
Example 04 - Prompt Fallback Strategy
=======================================

Demonstrates resilience patterns for Langfuse prompt management:
1. Using the `fallback` parameter with get_prompt() so the app works
   even when Langfuse is unreachable
2. Using `cache_ttl_seconds` to control how long prompts are cached locally
3. Simulating a Langfuse outage and observing fallback behavior
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from shared.config import config, get_langfuse_client, get_openai_client
from langfuse import observe, get_client

langfuse = get_langfuse_client()
client = get_openai_client()

PROMPT_NAME = "qa-prompt"

# ------------------------------------------------------------------
# Define a fallback prompt -- this is used when Langfuse is unreachable
# and there is no cached version available.
# ------------------------------------------------------------------
FALLBACK_PROMPT = [
    {
        "role": "system",
        "content": (
            "You are a helpful assistant. Answer the question based on "
            "the provided context.\n\nContext:\n{{context}}"
        ),
    },
    {"role": "user", "content": "{{question}}"},
]


def ensure_prompt_exists():
    """Make sure the prompt exists in Langfuse for the demo."""
    try:
        langfuse.get_prompt(PROMPT_NAME, type="chat")
        print("  Prompt already exists in Langfuse.")
    except Exception:
        langfuse.create_prompt(
            name=PROMPT_NAME,
            type="chat",
            prompt=[
                {
                    "role": "system",
                    "content": (
                        "You are a precise Q&A assistant. Answer using ONLY "
                        "the provided context.\n\nContext:\n{{context}}"
                    ),
                },
                {"role": "user", "content": "{{question}}"},
            ],
            labels=["production"],
            config={"temperature": 0.3},
        )
        print("  Created prompt in Langfuse.")


@observe()
def ask_with_fallback(question: str, context: str, use_cache_ttl: int = 60) -> str:
    """
    Fetch the prompt with a fallback so the app never crashes even if
    Langfuse is down.
    """

    # ------------------------------------------------------------------
    # KEY POINT: `fallback` provides a default prompt when Langfuse is
    # unreachable AND there is no cached version.
    #
    # `cache_ttl_seconds` controls how long the prompt is cached locally.
    # After this time, the SDK refetches from Langfuse on the next call.
    # ------------------------------------------------------------------
    prompt = langfuse.get_prompt(
        PROMPT_NAME,
        type="chat",
        fallback=FALLBACK_PROMPT,
        cache_ttl_seconds=use_cache_ttl,
    )

    # Check if we got the Langfuse version or the fallback
    is_fallback = prompt.is_fallback
    print(f"  Using fallback: {is_fallback} | Prompt version: {prompt.version}")

    compiled = prompt.compile(question=question, context=context)

    response = client.chat.completions.create(
        model=config["azure_openai_deployment"],
        messages=compiled,
        temperature=0.3,
        max_completion_tokens=300,
    )

    return response.choices[0].message.content


def main():
    print("=== 04 Fallback Strategy ===\n")

    question = "What is the password policy?"
    context = (
        "Document: Password Policy\n"
        "Passwords must be at least 14 characters long and include uppercase, "
        "lowercase, numbers, and special characters. Passwords expire every 90 days."
    )

    # Step 1: Normal operation -- prompt fetched from Langfuse
    print("Step 1: Normal operation (Langfuse reachable)")
    ensure_prompt_exists()
    answer = ask_with_fallback(question, context)
    print(f"  Answer: {answer}\n")

    # Step 2: Simulate Langfuse being unreachable
    print("Step 2: Simulating Langfuse outage...")
    original_host = os.environ.get("LANGFUSE_HOST", "")

    # ------------------------------------------------------------------
    # Temporarily point to an unreachable host.  The SDK will fail to
    # fetch the prompt and fall back to the cached version or the
    # provided fallback.
    # ------------------------------------------------------------------
    os.environ["LANGFUSE_HOST"] = "http://localhost:19999"  # unreachable
    from langfuse import Langfuse

    broken_langfuse = Langfuse(
        host="http://localhost:19999",
        public_key=config["langfuse_public_key"],
        secret_key=config["langfuse_secret_key"],
    )

    try:
        prompt = broken_langfuse.get_prompt(
            PROMPT_NAME,
            type="chat",
            fallback=FALLBACK_PROMPT,
            cache_ttl_seconds=0,  # force refetch (no cache)
        )
        is_fallback = prompt.is_fallback
        print(f"  Using fallback: {is_fallback}")
        compiled = prompt.compile(question=question, context=context)
        print(f"  Compiled prompt has {len(compiled)} messages -- app still works!")
    except Exception as e:
        print(f"  Error (unexpected): {e}")

    # Step 3: Restore connection
    print("\nStep 3: Restoring Langfuse connection...")
    os.environ["LANGFUSE_HOST"] = original_host
    answer = ask_with_fallback(question, context, use_cache_ttl=0)
    print(f"  Answer: {answer}\n")

    get_client().flush()
    langfuse.flush()
    print("Done. Fallback strategy keeps the app resilient to Langfuse outages.")


if __name__ == "__main__":
    main()
