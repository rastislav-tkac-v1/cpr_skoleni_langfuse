"""
Example 06 - Evaluation Datasets
==================================

Demonstrates Langfuse evaluation workflows:
1. Creating a dataset with QA items
2. Defining a task function (simple QA pipeline)
3. Defining evaluators (substring match + LLM-as-judge)
4. Running an experiment and printing results
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from shared.config import config, get_langfuse_client, get_openai_client
from langfuse import observe, get_client, Evaluation

langfuse = get_langfuse_client()
client = get_openai_client()

DATASET_NAME = "qa-eval"

# ------------------------------------------------------------------
# QA evaluation items: question, expected_answer, metadata
# ------------------------------------------------------------------
EVAL_ITEMS = [
    {
        "input": {"question": "How long must passwords be according to the password policy?"},
        "expected_output": "at least 14 characters",
        "metadata": {"category": "IT Security", "doc_id": "doc-002"},
    },
    {
        "input": {"question": "What is the VPN inactivity timeout?"},
        "expected_output": "12 hours",
        "metadata": {"category": "IT Security", "doc_id": "doc-001"},
    },
    {
        "input": {"question": "How many days of annual leave are employees entitled to?"},
        "expected_output": "25 days",
        "metadata": {"category": "HR Policy", "doc_id": "doc-017"},
    },
    {
        "input": {"question": "What is the RPO for critical systems?"},
        "expected_output": "1 hour",
        "metadata": {"category": "IT Security", "doc_id": "doc-024"},
    },
    {
        "input": {"question": "What tool is used for CI/CD pipelines?"},
        "expected_output": "Azure DevOps",
        "metadata": {"category": "Development", "doc_id": "doc-010"},
    },
]


def create_dataset():
    """Create the evaluation dataset in Langfuse."""

    # Create or get existing dataset
    langfuse.create_dataset(
        name=DATASET_NAME,
        description="QA evaluation set for corporate knowledge base",
        metadata={"version": "1.0", "num_items": len(EVAL_ITEMS)},
    )

    for i, item in enumerate(EVAL_ITEMS):
        langfuse.create_dataset_item(
            dataset_name=DATASET_NAME,
            input=item["input"],
            expected_output=item["expected_output"],
            metadata=item["metadata"],
        )

    print(f"  Created dataset '{DATASET_NAME}' with {len(EVAL_ITEMS)} items")


# ------------------------------------------------------------------
# Task function: the QA pipeline we want to evaluate
# ------------------------------------------------------------------
@observe()
def qa_task(question: str) -> str:
    """Simple QA pipeline that answers questions using Azure OpenAI."""

    response = client.chat.completions.create(
        model=config["azure_openai_deployment"],
        messages=[
            {
                "role": "system",
                "content": (
                    "You are a Q&A assistant for a corporate knowledge base. "
                    "Answer questions concisely based on your knowledge. "
                    "Keep answers to 1-2 sentences."
                ),
            },
            {"role": "user", "content": question},
        ],
        temperature=0,
        max_completion_tokens=200,
    )

    answer = response.choices[0].message.content
    get_client().update_current_span(output=answer)
    return answer


# ------------------------------------------------------------------
# Evaluators
# ------------------------------------------------------------------
def contains_expected(output: str, expected_output: str) -> dict:
    """
    Simple evaluator: checks if the expected answer substring is present
    in the model output (case-insensitive).

    Returns a score dict compatible with Langfuse dataset scoring.
    """
    passed = expected_output.lower() in output.lower()
    return {
        "name": "contains_expected",
        "value": 1.0 if passed else 0.0,
        "comment": f"Expected '{expected_output}' {'found' if passed else 'NOT found'} in output",
    }


@observe()
def llm_judge(question: str, output: str) -> dict:
    """
    LLM-as-judge evaluator: uses GPT-4o to grade answer quality
    on a 1-5 scale.
    """
    response = client.chat.completions.create(
        model=config["azure_openai_deployment"],
        messages=[
            {
                "role": "system",
                "content": (
                    "You are an answer quality evaluator. Grade the answer on a scale "
                    "of 1-5 where:\n"
                    "1 = completely wrong or irrelevant\n"
                    "2 = partially relevant but mostly incorrect\n"
                    "3 = relevant but incomplete or imprecise\n"
                    "4 = good answer with minor issues\n"
                    "5 = excellent, accurate, and complete answer\n\n"
                    "Reply with ONLY a JSON object: {\"score\": N, \"reason\": \"...\"}"
                ),
            },
            {
                "role": "user",
                "content": f"Question: {question}\nAnswer: {output}",
            },
        ],
        temperature=0,
        max_completion_tokens=150,
    )

    import json

    try:
        result = json.loads(response.choices[0].message.content)
        score = float(result.get("score", 3))
        reason = result.get("reason", "")
    except (json.JSONDecodeError, ValueError):
        score = 3.0
        reason = "Could not parse judge response"

    return {
        "name": "llm_quality_judge",
        "value": score,
        "comment": reason,
    }


def run_experiment():
    """
    Run the evaluation experiment using langfuse.run_experiment().

    This method handles tracing, dataset linking, and scoring automatically.
    We provide a task function and evaluator functions — Langfuse orchestrates
    the rest.
    """

    print(f"\nRunning experiment on dataset '{DATASET_NAME}'...\n")

    # Fetch the dataset items
    dataset = langfuse.get_dataset(DATASET_NAME)

    # ------------------------------------------------------------------
    # Task function: receives a dataset item, returns the model output.
    # Langfuse automatically creates a trace for each item.
    # ------------------------------------------------------------------
    def task(item):
        question = item.input["question"]
        print(f"  Q: {question}")
        answer = qa_task(question)
        print(f"    A: {answer[:80]}...")
        return answer

    # ------------------------------------------------------------------
    # Evaluator functions: receive keyword args (input, output,
    # expected_output, metadata) and return a dict with name, value,
    # and optionally comment.
    # ------------------------------------------------------------------
    def eval_contains(*, output, expected_output, **kwargs):
        result = contains_expected(output, expected_output)
        return Evaluation(name=result["name"], value=result["value"], comment=result["comment"])

    def eval_quality(*, input, output, **kwargs):
        result = llm_judge(input["question"], output)
        return Evaluation(name=result["name"], value=result["value"], comment=result["comment"])

    # ------------------------------------------------------------------
    # run_experiment() handles: running the task on each item, linking
    # traces to the dataset, running evaluators, and scoring.
    # ------------------------------------------------------------------
    langfuse.run_experiment(
        name="qa-experiment-v1",
        data=dataset.items,
        task=task,
        evaluators=[eval_contains, eval_quality],
        max_concurrency=1,  # sequential for clearer console output
    )

    # Print summary
    print()
    print("=" * 60)
    print("Experiment complete. Check Langfuse datasets tab for details.")
    print("=" * 60)


def main():
    print("=== 06 Evaluation Datasets ===\n")

    print("Step 1: Creating dataset...")
    create_dataset()

    print("\nStep 2: Running experiment...")
    run_experiment()

    get_client().flush()
    langfuse.flush()

    print("\nDone. Check Langfuse datasets tab for detailed results.")


if __name__ == "__main__":
    main()
