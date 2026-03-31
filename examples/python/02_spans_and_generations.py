"""
Example 02 - Spans and Generations with @observe
==================================================

This example shows how to use the @observe decorator to create a nested
trace tree with spans and generations.  Unlike the drop-in replacement
approach (example 01), here we use the *standard* openai AzureOpenAI client
and control tracing explicitly through decorators.

Trace tree produced:
  main_pipeline (trace)
   +-- classify_input (span / generation)
   +-- generate_response (span / generation)
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from shared.config import config, get_openai_client

# ------------------------------------------------------------------
# KEY POINT: @observe turns any function into a Langfuse span.
# If the function calls the LLM, Langfuse records it as a generation.
# get_client() gives access to the current trace/span for adding
# metadata, scores, tags, etc.
# ------------------------------------------------------------------
from langfuse import observe, get_client

client = get_openai_client()


@observe()
def classify_input(user_message: str) -> str:
    """Classify the user message into a category."""

    # Add metadata to the current span
    get_client().update_current_span(
        metadata={"step": "classification"},
    )

    response = client.chat.completions.create(
        model=config["azure_openai_deployment"],
        messages=[
            {
                "role": "system",
                "content": (
                    "Classify the following user message into exactly one category: "
                    "question, complaint, request, feedback. "
                    "Reply with only the category name."
                ),
            },
            {"role": "user", "content": user_message},
        ],
        temperature=0,
        max_completion_tokens=20,
    )

    category = response.choices[0].message.content.strip().lower()
    print(f"  Classification: {category}")

    # Update the span with the output
    get_client().update_current_span(output=category)
    return category


@observe()
def generate_response(user_message: str, category: str) -> str:
    """Generate a response based on the category and user message."""

    get_client().update_current_span(
        metadata={"step": "generation", "category": category},
    )

    response = client.chat.completions.create(
        model=config["azure_openai_deployment"],
        messages=[
            {
                "role": "system",
                "content": (
                    f"The user message has been classified as: {category}. "
                    "Respond appropriately and helpfully. Keep it concise."
                ),
            },
            {"role": "user", "content": user_message},
        ],
        temperature=0.5,
        max_completion_tokens=300,
    )

    answer = response.choices[0].message.content
    get_client().update_current_span(output=answer)
    return answer


@observe()
def main_pipeline(user_message: str) -> str:
    """
    Main orchestrating function.  Because it is decorated with @observe,
    it becomes the root trace. All @observe-decorated functions called
    inside it are nested as child spans.
    """

    # ------------------------------------------------------------------
    # Attach metadata, tags, and user_id to the trace.
    # ------------------------------------------------------------------
    get_client().update_current_trace(
        user_id="user-123",
        tags=["example-02", "pipeline"],
        metadata={"source": "training-script"},
    )

    # Step 1 -- classify
    category = classify_input(user_message)

    # Step 2 -- generate response
    answer = generate_response(user_message, category)

    # ------------------------------------------------------------------
    # Score the trace programmatically.  This is useful for automated
    # quality checks or user-feedback signals.
    # ------------------------------------------------------------------
    get_client().score_current_trace(
        name="user_satisfaction",
        value=1.0,  # e.g. thumbs-up
        comment="Simulated positive feedback",
    )

    return answer


def main():
    print("=== 02 Spans and Generations (@observe) ===\n")

    user_message = "I can't log into the VPN and I've been waiting for 2 hours!"
    print(f"User: {user_message}\n")

    answer = main_pipeline(user_message)
    print(f"\nAssistant: {answer}\n")

    # Flush to ensure all traces are sent
    get_client().flush()

    print("Trace sent to Langfuse. Check the trace tree in the dashboard.")


if __name__ == "__main__":
    main()
