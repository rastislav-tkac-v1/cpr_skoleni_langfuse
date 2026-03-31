"""
Example 05 - Model Selection and Comparison
=============================================

Compares different model deployments and configurations on a moderately
complex reasoning task.  Each call is traced to Langfuse with the model
name as a tag so results can be compared in the dashboard.
"""

import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from shared.config import config, get_openai_client
from langfuse import observe, get_client

client = get_openai_client()

# ------------------------------------------------------------------
# A moderately complex reasoning task for comparison
# ------------------------------------------------------------------
TEST_PROMPT = (
    "A company has 3 products: A, B, and C. "
    "Product A costs 100 EUR and has a 30% margin. "
    "Product B costs 250 EUR and has a 20% margin. "
    "Product C costs 50 EUR and has a 50% margin. "
    "Last month they sold 150 units of A, 80 units of B, and 300 units of C. "
    "Calculate: (1) Total revenue, (2) Total profit, "
    "(3) Which product contributed the most to total profit, "
    "and (4) What percentage of total profit came from Product C? "
    "Show your work step by step."
)

# ------------------------------------------------------------------
# Define model configurations to test.
# These use Azure deployment names from the environment config.
# Adjust if you have different deployments available.
# ------------------------------------------------------------------
# ------------------------------------------------------------------
# Adjust deployment names below to match your Azure OpenAI deployments.
# The default uses the .env AZURE_OPENAI_DEPLOYMENT_NAME for the primary
# model and expects additional deployments by name.
# ------------------------------------------------------------------
MODEL_CONFIGS = [
    {
        "name": "gpt-5.4-mini-temp0",
        "deployment": config["azure_openai_deployment"],  # from .env
        "temperature": 0.0,
        "max_completion_tokens": 800,
    },
    {
        "name": "gpt-5.4-mini-temp07",
        "deployment": config["azure_openai_deployment"],  # from .env
        "temperature": 0.7,
        "max_completion_tokens": 800,
    },
    {
        "name": "gpt-5.4-nano",
        "deployment": "gpt-5.4-nano",
        "temperature": 0.0,
        "max_completion_tokens": 800,
    },
    {
        "name": "gpt-5.4",
        "deployment": "gpt-5.4",
        "temperature": 0.0,
        "max_completion_tokens": 800,
    },
    {
        "name": "gpt-4.1-mini",
        "deployment": "gpt-4.1-mini",
        "temperature": 0.0,
        "max_completion_tokens": 800,
    },
]


@observe()
def run_model_test(model_config: dict) -> dict:
    """
    Run the test prompt with a specific model configuration.
    Returns timing and response info.
    """

    name = model_config["name"]

    # ------------------------------------------------------------------
    # Tag the trace with the model name so it is easy to filter and
    # compare runs in the Langfuse dashboard.
    # ------------------------------------------------------------------
    get_client().update_current_span(
        metadata={
            "model_config": name,
            "deployment": model_config["deployment"],
            "temperature": model_config["temperature"],
        },
    )

    start = time.time()

    response = client.chat.completions.create(
        model=model_config["deployment"],
        messages=[
            {
                "role": "system",
                "content": "You are a precise analyst. Show your calculations step by step.",
            },
            {"role": "user", "content": TEST_PROMPT},
        ],
        temperature=model_config["temperature"],
        max_completion_tokens=model_config["max_completion_tokens"],
    )

    elapsed = time.time() - start
    answer = response.choices[0].message.content
    tokens_used = response.usage.total_tokens if response.usage else 0

    get_client().update_current_span(output=answer)

    return {
        "name": name,
        "latency_s": round(elapsed, 2),
        "tokens": tokens_used,
        "answer_length": len(answer),
        "answer_preview": answer[:150] + "..." if len(answer) > 150 else answer,
    }


@observe()
def compare_models() -> list[dict]:
    """Run all model configs and collect results."""

    get_client().update_current_trace(
        tags=["model-comparison", "example-05"],
        metadata={"test_prompt_length": len(TEST_PROMPT)},
    )

    results = []
    for model_config in MODEL_CONFIGS:
        print(f"  Testing {model_config['name']}...")
        result = run_model_test(model_config)
        results.append(result)

    return results


def print_summary(results: list[dict]):
    """Print a comparison table."""

    print(f"\n{'Model':<25} {'Latency':>10} {'Tokens':>8} {'Answer len':>12}")
    print("-" * 60)
    for r in results:
        print(
            f"{r['name']:<25} {r['latency_s']:>8.2f}s {r['tokens']:>8} {r['answer_length']:>12}"
        )
    print()

    # Find fastest
    fastest = min(results, key=lambda x: x["latency_s"])
    print(f"Fastest: {fastest['name']} ({fastest['latency_s']}s)")


def main():
    print("=== 05 Model Selection and Comparison ===\n")
    print(f"Test prompt: {TEST_PROMPT[:80]}...\n")

    results = compare_models()
    print_summary(results)

    get_client().flush()
    print("Traces sent to Langfuse. Compare model runs in the dashboard.")


if __name__ == "__main__":
    main()
