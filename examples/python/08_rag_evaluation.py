"""
Example 08 - RAG Evaluation
=============================

Evaluates the RAG pipeline from 07_rag_app using Langfuse datasets with
three evaluators:
1. context_relevance - checks if retrieved docs match ground truth IDs
2. faithfulness_judge - LLM checks if answer is grounded in context
3. answer_relevance_judge - LLM checks if answer addresses the question
"""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from shared.config import config, get_langfuse_client, get_openai_client
from langfuse import observe, get_client, Evaluation

# Import RAG components
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from importlib import import_module

langfuse = get_langfuse_client()
client = get_openai_client()

DATASET_NAME = "rag-eval"

# ------------------------------------------------------------------
# 10 evaluation items with ground truth context doc IDs
# ------------------------------------------------------------------
EVAL_ITEMS = [
    {
        "input": {"question": "How do I connect to the corporate VPN?"},
        "expected_output": "Download the VPN client from the IT portal and use two-factor authentication.",
        "metadata": {"ground_truth_context_ids": ["doc-001"]},
    },
    {
        "input": {"question": "What are the password requirements?"},
        "expected_output": "At least 14 characters with uppercase, lowercase, numbers, and special characters. Expires every 90 days.",
        "metadata": {"ground_truth_context_ids": ["doc-002"]},
    },
    {
        "input": {"question": "Can I install any software on my work laptop?"},
        "expected_output": "Only approved software from the company catalog. New software requires IT ticket with manager approval.",
        "metadata": {"ground_truth_context_ids": ["doc-003"]},
    },
    {
        "input": {"question": "What is DataInsight and what does it do?"},
        "expected_output": "DataInsight is the flagship analytics platform for dashboards, queries, and automated reports.",
        "metadata": {"ground_truth_context_ids": ["doc-011", "doc-012"]},
    },
    {
        "input": {"question": "How do I report a security incident?"},
        "expected_output": "Contact the SOC at security@acmecorp.com or extension 4911 immediately.",
        "metadata": {"ground_truth_context_ids": ["doc-006"]},
    },
    {
        "input": {"question": "What are the data classification categories?"},
        "expected_output": "Public, Internal, Confidential, and Restricted.",
        "metadata": {"ground_truth_context_ids": ["doc-004"]},
    },
    {
        "input": {"question": "How does SmartDoc process documents?"},
        "expected_output": "Uses Azure Document Intelligence for OCR and GPT-4o for entity extraction, processing ~50 docs/min.",
        "metadata": {"ground_truth_context_ids": ["doc-013", "doc-014"]},
    },
    {
        "input": {"question": "What is the minimum code coverage for CI/CD pipelines?"},
        "expected_output": "80% code coverage is required.",
        "metadata": {"ground_truth_context_ids": ["doc-010"]},
    },
    {
        "input": {"question": "How many days of leave can I carry over to next year?"},
        "expected_output": "Up to 5 days of unused annual leave can be carried over.",
        "metadata": {"ground_truth_context_ids": ["doc-017"]},
    },
    {
        "input": {"question": "What is the disaster recovery RTO for critical systems?"},
        "expected_output": "4 hours RTO for critical systems.",
        "metadata": {"ground_truth_context_ids": ["doc-024"]},
    },
]


def create_dataset():
    """Create the RAG evaluation dataset in Langfuse."""
    langfuse.create_dataset(
        name=DATASET_NAME,
        description="RAG evaluation set with ground truth context IDs",
        metadata={"version": "1.0", "num_items": len(EVAL_ITEMS)},
    )

    for item in EVAL_ITEMS:
        langfuse.create_dataset_item(
            dataset_name=DATASET_NAME,
            input=item["input"],
            expected_output=item["expected_output"],
            metadata=item["metadata"],
        )

    print(f"  Created dataset '{DATASET_NAME}' with {len(EVAL_ITEMS)} items")


# ------------------------------------------------------------------
# Evaluators
# ------------------------------------------------------------------


def context_relevance(retrieved_doc_ids: list[str], ground_truth_ids: list[str]) -> dict:
    """
    Evaluator 1: checks what fraction of ground truth doc IDs appear
    in the retrieved documents (recall).
    """
    if not ground_truth_ids:
        return {"name": "context_relevance", "value": 1.0, "comment": "No ground truth IDs"}

    hits = sum(1 for gt_id in ground_truth_ids if gt_id in retrieved_doc_ids)
    recall = hits / len(ground_truth_ids)

    return {
        "name": "context_relevance",
        "value": recall,
        "comment": (
            f"Retrieved {retrieved_doc_ids}, ground truth {ground_truth_ids}. "
            f"Recall: {hits}/{len(ground_truth_ids)}"
        ),
    }


@observe()
def faithfulness_judge(question: str, answer: str, context: str) -> dict:
    """
    Evaluator 2: LLM-as-judge checking if the answer is grounded
    in the retrieved context (no hallucination).
    """
    response = client.chat.completions.create(
        model=config["azure_openai_deployment"],
        messages=[
            {
                "role": "system",
                "content": (
                    "You are a faithfulness evaluator. Determine if the answer is "
                    "fully supported by the provided context. Score 1-5:\n"
                    "1 = answer contains major claims not in context (hallucination)\n"
                    "2 = answer has some unsupported claims\n"
                    "3 = answer is mostly supported but has minor extrapolations\n"
                    "4 = answer is well supported with minor phrasing differences\n"
                    "5 = answer is fully grounded in the context\n\n"
                    "Reply with ONLY a JSON object: {\"score\": N, \"reason\": \"...\"}"
                ),
            },
            {
                "role": "user",
                "content": (
                    f"Context:\n{context}\n\n"
                    f"Question: {question}\n"
                    f"Answer: {answer}"
                ),
            },
        ],
        temperature=0,
        max_completion_tokens=200,
    )

    try:
        result = json.loads(response.choices[0].message.content)
        score = float(result.get("score", 3))
        reason = result.get("reason", "")
    except (json.JSONDecodeError, ValueError):
        score = 3.0
        reason = "Could not parse judge response"

    return {"name": "faithfulness", "value": score, "comment": reason}


@observe()
def answer_relevance_judge(question: str, answer: str) -> dict:
    """
    Evaluator 3: LLM-as-judge checking if the answer actually
    addresses the question.
    """
    response = client.chat.completions.create(
        model=config["azure_openai_deployment"],
        messages=[
            {
                "role": "system",
                "content": (
                    "You are an answer relevance evaluator. Determine if the answer "
                    "directly addresses the question. Score 1-5:\n"
                    "1 = answer is completely irrelevant to the question\n"
                    "2 = answer is tangentially related but doesn't address the question\n"
                    "3 = answer partially addresses the question\n"
                    "4 = answer addresses the question well with minor gaps\n"
                    "5 = answer directly and fully addresses the question\n\n"
                    "Reply with ONLY a JSON object: {\"score\": N, \"reason\": \"...\"}"
                ),
            },
            {
                "role": "user",
                "content": f"Question: {question}\nAnswer: {answer}",
            },
        ],
        temperature=0,
        max_completion_tokens=200,
    )

    try:
        result = json.loads(response.choices[0].message.content)
        score = float(result.get("score", 3))
        reason = result.get("reason", "")
    except (json.JSONDecodeError, ValueError):
        score = 3.0
        reason = "Could not parse judge response"

    return {"name": "answer_relevance", "value": score, "comment": reason}


def run_experiment():
    """
    Run the RAG evaluation experiment using langfuse.run_experiment().

    The task function returns a rich dict with the answer, retrieved doc IDs,
    and context string so evaluators can assess retrieval and faithfulness.
    """

    print("\nLoading RAG pipeline components...")

    # Import RAG pipeline components
    # 07_rag_app is a package (has __init__.py) but its name starts with
    # a digit, so we use importlib to import it.
    import importlib
    doc_loader = importlib.import_module("07_rag_app.document_loader")
    vs_module = importlib.import_module("07_rag_app.vector_store")
    pipeline_module = importlib.import_module("07_rag_app.rag_pipeline")

    documents = doc_loader.load_documents()
    vector_store = vs_module.InMemoryVectorStore()
    vector_store.embed_documents(documents)

    print(f"\nRunning experiment on dataset '{DATASET_NAME}'...\n")

    dataset = langfuse.get_dataset(DATASET_NAME)

    # ------------------------------------------------------------------
    # Task function: runs the RAG pipeline and returns a dict with all
    # info the evaluators need (answer, retrieved IDs, context string).
    # ------------------------------------------------------------------
    def task(item):
        question = item.input["question"]
        print(f"  Q: {question}")

        rag_result = pipeline_module.run_rag_pipeline(question, vector_store)

        answer = rag_result["answer"]
        retrieved_ids = [s["id"] for s in rag_result["sources"]]

        # Build context string for faithfulness evaluation
        retrieved_docs_full = [
            doc for doc in documents if doc["id"] in retrieved_ids
        ]
        context_str = "\n\n".join(
            f"[{d['id']}] {d['title']}: {d['content']}" for d in retrieved_docs_full
        )

        print(f"    A: {answer[:80]}...")

        return {
            "answer": answer,
            "retrieved_ids": retrieved_ids,
            "context_str": context_str,
        }

    # ------------------------------------------------------------------
    # Evaluators: receive keyword args (input, output, expected_output,
    # metadata) and return an Evaluation object.
    # ------------------------------------------------------------------
    def eval_context_relevance(*, output, metadata, **kwargs):
        ground_truth_ids = metadata.get("ground_truth_context_ids", [])
        result = context_relevance(output["retrieved_ids"], ground_truth_ids)
        return Evaluation(name=result["name"], value=result["value"], comment=result["comment"])

    def eval_faithfulness(*, input, output, **kwargs):
        result = faithfulness_judge(input["question"], output["answer"], output["context_str"])
        return Evaluation(name=result["name"], value=result["value"], comment=result["comment"])

    def eval_answer_relevance(*, input, output, **kwargs):
        result = answer_relevance_judge(input["question"], output["answer"])
        return Evaluation(name=result["name"], value=result["value"], comment=result["comment"])

    # ------------------------------------------------------------------
    # run_experiment() handles tracing, dataset linking, and scoring.
    # ------------------------------------------------------------------
    langfuse.run_experiment(
        name="rag-experiment-v1",
        data=dataset.items,
        task=task,
        evaluators=[eval_context_relevance, eval_faithfulness, eval_answer_relevance],
        max_concurrency=1,
    )

    print("\n" + "=" * 70)
    print("Experiment complete. Check Langfuse datasets tab for detailed results.")
    print("=" * 70)


def main():
    print("=== 08 RAG Evaluation ===\n")

    print("Step 1: Creating dataset...")
    create_dataset()

    print("\nStep 2: Running experiment...")
    run_experiment()

    get_client().flush()
    langfuse.flush()

    print("\nDone. Check Langfuse datasets tab for detailed RAG evaluation results.")


if __name__ == "__main__":
    main()
