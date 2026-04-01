"""
Example 08b - RAG Evaluation with RAGAS
========================================

Same evaluation as 08_rag_evaluation.py, but using RAGAS pre-built
evaluators instead of hand-rolled LLM-as-judge prompts.

RAGAS provides battle-tested evaluation metrics for RAG pipelines:
- Faithfulness: is the answer grounded in the retrieved context?
- Answer Relevancy: does the answer address the question?
- Context Precision: are the retrieved docs relevant to the question?
- Context Recall: were the right docs retrieved vs ground truth?

RAGAS metrics are used as evaluators inside Langfuse's run_experiment().
"""

import os
import sys
import asyncio
import importlib

# RAGAS metrics are async; Langfuse run_experiment also uses async internally.
# nest_asyncio allows running async code inside an already-running event loop.
import nest_asyncio
nest_asyncio.apply()

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from shared.config import config, get_langfuse_client, get_openai_client
from langfuse import observe, get_client, Evaluation

langfuse = get_langfuse_client()
client = get_openai_client()

DATASET_NAME = "rag-eval-ragas"

# ------------------------------------------------------------------
# Same evaluation items as 08_rag_evaluation.py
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
]


def create_dataset():
    """Create the evaluation dataset in Langfuse."""
    langfuse.create_dataset(
        name=DATASET_NAME,
        description="RAG evaluation set for RAGAS metrics",
        metadata={"version": "1.0", "evaluator": "ragas"},
    )

    for item in EVAL_ITEMS:
        langfuse.create_dataset_item(
            dataset_name=DATASET_NAME,
            input=item["input"],
            expected_output=item["expected_output"],
            metadata=item["metadata"],
        )

    print(f"  Created dataset '{DATASET_NAME}' with {len(EVAL_ITEMS)} items")


def run_experiment():
    """Run RAG evaluation using RAGAS metrics inside Langfuse run_experiment()."""

    # ------------------------------------------------------------------
    # Set up RAGAS metrics with Azure OpenAI as the judge LLM
    # ------------------------------------------------------------------
    from openai import AzureOpenAI as AzureOpenAIClient
    from ragas.llms import llm_factory
    from ragas.embeddings.base import LangchainEmbeddingsWrapper
    from langchain_openai import AzureOpenAIEmbeddings
    from ragas.metrics._faithfulness import Faithfulness
    from ragas.metrics._answer_relevance import AnswerRelevancy
    from ragas.metrics._context_precision import ContextPrecision
    from ragas import SingleTurnSample

    # Create an Azure OpenAI client for RAGAS judge calls.
    # RAGAS internally uses max_tokens, which newer models don't support.
    # Use gpt-4.1-mini as the judge if your primary model rejects max_tokens,
    # or set the RAGAS judge deployment below to a compatible model.
    judge_deployment = os.environ.get(
        "RAGAS_JUDGE_DEPLOYMENT", "gpt-4.1-mini"
    )
    azure_client = AzureOpenAIClient(
        azure_endpoint=config["azure_openai_endpoint"],
        api_key=config["azure_openai_api_key"],
        api_version=config["azure_openai_api_version"],
    )
    judge_llm = llm_factory(
        judge_deployment,
        client=azure_client,
    )
    print(f"  RAGAS judge model: {judge_deployment}")

    # Embeddings model for AnswerRelevancy (needs semantic similarity)
    judge_embeddings = LangchainEmbeddingsWrapper(AzureOpenAIEmbeddings(
        azure_endpoint=config["azure_openai_endpoint"],
        api_key=config["azure_openai_api_key"],
        api_version=config["azure_openai_api_version"],
        azure_deployment=config["azure_openai_embedding_deployment"],
    ))

    # Initialize RAGAS metrics with the judge LLM (and embeddings where needed)
    faithfulness = Faithfulness(llm=judge_llm)
    answer_relevancy = AnswerRelevancy(llm=judge_llm, embeddings=judge_embeddings)
    context_precision = ContextPrecision(llm=judge_llm)

    # ------------------------------------------------------------------
    # Set up RAG pipeline
    # ------------------------------------------------------------------
    print("\nLoading RAG pipeline components...")

    doc_loader = importlib.import_module("07_rag_app.document_loader")
    vs_module = importlib.import_module("07_rag_app.vector_store")
    pipeline_module = importlib.import_module("07_rag_app.rag_pipeline")

    documents = doc_loader.load_documents()
    vector_store = vs_module.InMemoryVectorStore()
    vector_store.embed_documents(documents)

    print(f"\nRunning experiment on dataset '{DATASET_NAME}'...\n")

    dataset = langfuse.get_dataset(DATASET_NAME)

    # ------------------------------------------------------------------
    # Task function: runs RAG pipeline, returns rich output dict
    # ------------------------------------------------------------------
    def task(item):
        question = item.input["question"]
        print(f"  Q: {question}")

        rag_result = pipeline_module.run_rag_pipeline(question, vector_store)

        answer = rag_result["answer"]
        retrieved_ids = [s["id"] for s in rag_result["sources"]]

        # Collect retrieved document texts for RAGAS
        retrieved_docs_full = [
            doc for doc in documents if doc["id"] in retrieved_ids
        ]
        retrieved_contexts = [
            f"[{d['id']}] {d['title']}: {d['content']}" for d in retrieved_docs_full
        ]

        print(f"    A: {answer[:80]}...")

        return {
            "answer": answer,
            "retrieved_ids": retrieved_ids,
            "retrieved_contexts": retrieved_contexts,
        }

    # ------------------------------------------------------------------
    # RAGAS evaluators wrapped for Langfuse run_experiment()
    #
    # Each evaluator:
    # 1. Builds a RAGAS SingleTurnSample from the task output
    # 2. Calls the RAGAS metric's single_turn_ascore()
    # 3. Returns a Langfuse Evaluation object
    # ------------------------------------------------------------------
    def eval_faithfulness(*, input, output, **kwargs):
        """RAGAS Faithfulness: is the answer grounded in the context?"""
        sample = SingleTurnSample(
            user_input=input["question"],
            response=output["answer"],
            retrieved_contexts=output["retrieved_contexts"],
        )
        score = asyncio.get_event_loop().run_until_complete(
            faithfulness.single_turn_ascore(sample)
        )
        print(f"    Faithfulness: {score:.2f}")
        return Evaluation(name="ragas_faithfulness", value=float(score))

    def eval_answer_relevancy(*, input, output, **kwargs):
        """RAGAS Answer Relevancy: does the answer address the question?"""
        sample = SingleTurnSample(
            user_input=input["question"],
            response=output["answer"],
            retrieved_contexts=output["retrieved_contexts"],
        )
        score = asyncio.get_event_loop().run_until_complete(
            answer_relevancy.single_turn_ascore(sample)
        )
        print(f"    Answer Relevancy: {score:.2f}")
        return Evaluation(name="ragas_answer_relevancy", value=float(score))

    def eval_context_precision(*, input, output, expected_output, **kwargs):
        """RAGAS Context Precision: are the retrieved docs relevant?"""
        sample = SingleTurnSample(
            user_input=input["question"],
            response=output["answer"],
            retrieved_contexts=output["retrieved_contexts"],
            reference=expected_output,
        )
        score = asyncio.get_event_loop().run_until_complete(
            context_precision.single_turn_ascore(sample)
        )
        print(f"    Context Precision: {score:.2f}")
        return Evaluation(name="ragas_context_precision", value=float(score))

    # ------------------------------------------------------------------
    # Run the experiment
    # ------------------------------------------------------------------
    langfuse.run_experiment(
        name="rag-ragas-experiment-v1",
        data=dataset.items,
        task=task,
        evaluators=[eval_faithfulness, eval_answer_relevancy, eval_context_precision],
        max_concurrency=1,
    )

    print("\n" + "=" * 70)
    print("Experiment complete. Check Langfuse datasets tab for RAGAS scores.")
    print("=" * 70)


def main():
    print("=== 08b RAG Evaluation with RAGAS ===\n")

    print("Step 1: Creating dataset...")
    create_dataset()

    print("\nStep 2: Running experiment with RAGAS evaluators...")
    run_experiment()

    get_client().flush()
    langfuse.flush()

    print("\nDone. Compare RAGAS scores vs hand-rolled scores in Langfuse.")


if __name__ == "__main__":
    main()
