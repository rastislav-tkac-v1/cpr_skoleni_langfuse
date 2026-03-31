"""
Example 03 - Prompt Management
================================

Demonstrates Langfuse prompt management features:
1. Creating / updating prompts (chat type) via the SDK
2. Fetching prompts by name and label
3. Compiling prompts with variables
4. Linking a generation to its managed prompt
5. Prompt versioning (v1 -> v2)
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from shared.config import config, get_langfuse_client, get_openai_client
from langfuse import observe, get_client

langfuse = get_langfuse_client()
client = get_openai_client()

PROMPT_NAME = "qa-prompt"


def create_prompt_v1():
    """Create version 1 of the QA prompt in Langfuse."""

    # ------------------------------------------------------------------
    # Create a CHAT prompt.  The prompt body is a list of messages with
    # {{variable}} placeholders that can be compiled later.
    # ------------------------------------------------------------------
    langfuse.create_prompt(
        name=PROMPT_NAME,
        type="chat",
        prompt=[
            {
                "role": "system",
                "content": (
                    "You are a helpful Q&A assistant for a corporate knowledge base. "
                    "Answer the question based on the provided context. "
                    "If the context doesn't contain the answer, say so.\n\n"
                    "Context:\n{{context}}"
                ),
            },
            {"role": "user", "content": "{{question}}"},
        ],
        labels=["production"],  # label this version as production-ready
        config={"temperature": 0.3, "max_completion_tokens": 500},
    )
    print("  Created prompt v1 with label 'production'")


def create_prompt_v2():
    """Create version 2 with an improved system prompt."""

    langfuse.create_prompt(
        name=PROMPT_NAME,
        type="chat",
        prompt=[
            {
                "role": "system",
                "content": (
                    "You are a precise Q&A assistant for AcmeCorp's internal knowledge base. "
                    "Answer the question using ONLY the provided context. "
                    "If the context does not contain sufficient information, reply: "
                    "'I don't have enough information to answer that.'\n\n"
                    "Be concise. Cite the document title when possible.\n\n"
                    "Context:\n{{context}}"
                ),
            },
            {"role": "user", "content": "{{question}}"},
        ],
        labels=["staging"],  # initially staged, not yet production
        config={"temperature": 0.2, "max_completion_tokens": 400},
    )
    print("  Created prompt v2 with label 'staging'")


@observe()
def answer_question(question: str, context: str) -> str:
    """
    Fetch the managed prompt, compile it with variables, and call the LLM.
    The generation is linked back to the Langfuse prompt for tracking.
    """

    # ------------------------------------------------------------------
    # Fetch the prompt by name and label.  Langfuse returns the latest
    # version with that label.
    # ------------------------------------------------------------------
    prompt = langfuse.get_prompt(PROMPT_NAME, label="production", type="chat")
    print(f"  Using prompt '{prompt.name}' version {prompt.version}")

    # ------------------------------------------------------------------
    # Compile the prompt -- replaces {{variable}} placeholders with
    # actual values and returns a list of message dicts.
    # ------------------------------------------------------------------
    compiled_messages = prompt.compile(question=question, context=context)

    # Read prompt-level config (temperature, max_completion_tokens, etc.)
    prompt_config = prompt.config

    # ------------------------------------------------------------------
    # Link this generation to the managed prompt so Langfuse can track
    # which prompt version produced which outputs.
    # ------------------------------------------------------------------
    get_client().update_current_span(
        metadata={"prompt_version": prompt.version},
    )

    response = client.chat.completions.create(
        model=config["azure_openai_deployment"],
        messages=compiled_messages,
        temperature=prompt_config.get("temperature", 0.3),
        max_completion_tokens=prompt_config.get("max_completion_tokens", 500),
    )

    answer = response.choices[0].message.content
    get_client().update_current_span(output=answer)
    return answer


def main():
    print("=== 03 Prompt Management ===\n")

    # Step 1: Create v1 of the prompt
    print("Step 1: Creating prompt v1...")
    create_prompt_v1()

    # Step 2: Create v2 (new version, different label)
    print("\nStep 2: Creating prompt v2...")
    create_prompt_v2()

    # Step 3: Use the production-labelled prompt (v1) in a generation
    print("\nStep 3: Answering a question using the 'production' prompt...")
    context = (
        "Document: VPN Access Policy\n"
        "All employees must use the corporate VPN when accessing internal systems "
        "remotely. Two-factor authentication is required for VPN connections. "
        "VPN sessions automatically disconnect after 12 hours of inactivity."
    )
    question = "How long before the VPN disconnects due to inactivity?"

    answer = answer_question(question, context)
    print(f"\n  Q: {question}")
    print(f"  A: {answer}")

    # Flush traces
    get_client().flush()
    langfuse.flush()

    print("\nDone. Check Langfuse for prompt versions and linked generations.")


if __name__ == "__main__":
    main()
