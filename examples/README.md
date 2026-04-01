# Training Examples

## Prerequisites

1. Local Langfuse running (`make up` from repo root)
2. `.env` file configured (copy from `.env.template`)
3. Azure OpenAI access with GPT-4o and text-embedding-3-small deployments

## Python Examples

```bash
cd examples/python
pip install -r requirements.txt
```

| # | File | Topic | What to Expect in Langfuse |
|---|------|-------|---------------------------|
| 01 | `01_basic_tracing.py` | Basic tracing with drop-in replacement | Single trace with one generation |
| 02 | `02_spans_and_generations.py` | Nested spans and scoring | Trace with child spans: classify → generate, plus a score |
| 03 | `03_prompt_management.py` | Prompt versioning | Prompt created/updated in Prompts tab, generation linked to prompt |
| 04 | `04_fallback_strategy.py` | Resilience when Langfuse is down | Shows fallback behavior, then normal operation |
| 05 | `05_model_selection.py` | Multi-model comparison | Multiple traces tagged by model name |
| 06 | `06_evaluation_datasets.py` | Datasets and experiments | Dataset "qa-eval" with experiment results |
| 07 | `python -m 07_rag_app` | Complete RAG application | Rich traces: retrieve → augment → generate hierarchy |
| 08 | `08_rag_evaluation.py` | RAG pipeline evaluation | Dataset "rag-eval" with faithfulness/relevance scores |
| 08b | `08b_rag_evaluation_ragas.py` | RAG evaluation with RAGAS | Dataset "rag-eval-ragas" with RAGAS metrics (faithfulness, relevancy, precision) |
| 09 | `09_langgraph_agent.py` | LangGraph agent with tools | Agent trace tree: reasoning → tool calls → answer |

## .NET Examples

```bash
cd examples/dotnet
dotnet build LangfuseTraining.sln
```

| # | Project | Topic | What to Expect in Langfuse |
|---|---------|-------|---------------------------|
| 01 | `01-BasicTracing` | Basic OTEL tracing | Single trace with generation span |
| 02 | `02-SpansAndGenerations` | Nested spans and scoring | Trace with classify → generate spans, score attached |
| 03 | `03-PromptManagement` | Prompt fetch via REST API | Generation using fetched prompt |
| 04 | `04-FallbackStrategy` | Cache + fallback chain | Shows fallback levels when Langfuse is unreachable |
| 05 | `05-RagApp` | Complete RAG application | Rich traces: retrieve → augment → generate hierarchy |

Run individual examples:
```bash
dotnet run --project 01-BasicTracing
dotnet run --project 05-RagApp
```

## RAG Application

Both the .NET and Python RAG apps:
1. Load 30 sample documents from `data/knowledge-base.json`
2. Generate embeddings using Azure OpenAI (text-embedding-3-small)
3. Store in an in-memory vector store
4. Run an interactive Q&A loop

Sample questions to try:
- "What is the password policy?"
- "How do I install software on my laptop?"
- "What AI tools are approved for use?"
- "Tell me about the DataInsight platform"
- "What is the incident response procedure?"
- "What are the CI/CD pipeline requirements?"
