# RAG Evaluation

### Module 7: Tracing, Evaluating, and Improving RAG Pipelines

Note: RAG is the most common production LLM pattern, and it is also the hardest to evaluate. Retrieval quality and generation quality are both critical, and failures in either are hard to detect without proper tooling. This module ties together everything we have learned.

---

## RAG Architecture Recap

```
         ┌────────────┐
         │   User      │
         │   Query     │
         └──────┬─────┘
                │
        ┌───────▼───────┐
        │  1. RETRIEVE   │  ← Vector search / hybrid search
        │  (Embeddings)  │
        └───────┬───────┘
                │ top-k documents
        ┌───────▼───────┐
        │  2. AUGMENT    │  ← Build prompt with context
        │  (Prompt)      │
        └───────┬───────┘
                │
        ┌───────▼───────┐
        │  3. GENERATE   │  ← LLM call
        │  (LLM)         │
        └───────┬───────┘
                │
         ┌──────▼─────┐
         │   Answer    │
         └────────────┘
```

Note: Every RAG system has these three stages. The quality of the final answer depends on the quality of each stage. A perfect LLM cannot fix bad retrieval, and perfect retrieval is wasted if the LLM hallucinates instead of using the context.

---

## RAG-Specific Failure Modes

| Failure | Stage | Symptom |
|---|---|---|
| **Retrieval miss** | Retrieve | Relevant docs not found |
| **Context stuffing** | Augment | Too many irrelevant docs dilute context |
| **Hallucination** | Generate | Answer not grounded in retrieved docs |
| **Wrong extraction** | Generate | LLM misreads the context |
| **Incomplete answer** | Generate | Answer omits key information from context |

Note: Each failure mode requires a different evaluation metric. Retrieval misses need context recall. Context stuffing needs context precision. Hallucination needs faithfulness. Understanding these modes helps you pick the right evaluators.

---

## Tracing a RAG Pipeline

--

### Python: Full RAG Trace

```python
from langfuse import observe, get_client
from langfuse.openai import openai

@observe()
def rag_pipeline(question: str) -> str:
    docs = retrieve(question)
    return generate(question, docs)

@observe(name="retriever")
def retrieve(query: str) -> list[dict]:
    results = vector_db.similarity_search(query, k=3)
    get_client().update_current_span(
        metadata={"num_results": len(results)},
    )
    return [{"text": r.text, "score": r.score}
            for r in results]

@observe(name="generator")
def generate(question: str, docs: list[dict]) -> str:
    context = "\n".join(d["text"] for d in docs)
    return openai.chat.completions.create(
        model="gpt-4o",
        max_completion_tokens=500,
        messages=[
            {"role": "system",
             "content": f"Answer using this context:\n{context}"},
            {"role": "user", "content": question},
        ],
    ).choices[0].message.content
```

Note: Each @observe-decorated function becomes an observation in the trace. The retriever is a span with metadata about results. The generator auto-captures the LLM call. In the Langfuse UI, you see the full tree: rag_pipeline -> retriever + generator.

--

### .NET: RAG Trace with OTEL

```csharp
var source = new ActivitySource("MyApp.Rag");

async Task<string> RagPipeline(string question)
{
    using (var trace = source.StartActivity("rag_pipeline"))
    {
        trace?.SetTag("langfuse.trace.input", question);

        var docs = await Retrieve(question);
        var answer = await Generate(question, docs);

        trace?.SetTag("langfuse.trace.output", answer);
        return answer;
    }
}

async Task<List<Document>> Retrieve(string query)
{
    using (var span = source.StartActivity("retriever"))
    {
        span?.SetTag("langfuse.span.input", query);
        var results = await vectorDb.SearchAsync(query, topK: 3);
        span?.SetTag("langfuse.span.output",
            JsonSerializer.Serialize(results));
        return results;
    }
}
```

Note: In .NET, each stage gets its own Activity. The key is setting langfuse.span.input and langfuse.span.output tags so Langfuse captures the data flowing through each stage. The LLM call in Generate is captured automatically via the OTEL exporter.

---

## Live Demo

### Running the RAG Sample App

```bash
# Start the sample app
cd examples/rag-sample
pip install -r requirements.txt
python app.py

# Ask a question
curl -X POST http://localhost:8000/ask \
  -H "Content-Type: application/json" \
  -d '{"question": "What is the refund policy?"}'
```

Then open **localhost:3000** and explore the trace.

Note: Let's run this together now. The sample app has a simple RAG pipeline over a set of FAQ documents. After asking a question, switch to the Langfuse UI and find the trace. You should see the retriever span with the retrieved documents and the generation with the LLM call.

--

### What to Look For in the Trace

```
Trace: rag_pipeline
 ├── Span: retriever (250ms)
 │    Input:  "What is the refund policy?"
 │    Output: [3 documents with similarity scores]
 │    Metadata: { num_results: 3, top_score: 0.89 }
 │
 └── Generation: gpt-4o (1.2s)
      Input:  [system + user messages with context]
      Output: "Our refund policy allows returns within..."
      Tokens: { prompt: 1200, completion: 150 }
      Cost:   $0.0045
```

Note: This view lets you debug the full pipeline. If the answer is wrong, check the retrieved documents first. Are the right docs there? If yes, the LLM is the problem. If no, the retriever is the problem. This diagnosis is impossible without tracing.

---

## RAG Evaluation Metrics

--

### The Four Key Metrics

| Metric | Question | Inputs |
|---|---|---|
| **Faithfulness** | Is the answer grounded in the context? | answer + context |
| **Answer Relevance** | Does the answer address the question? | answer + question |
| **Context Precision** | Are retrieved docs relevant? | contexts + question |
| **Context Recall** | Were all needed docs retrieved? | contexts + ground_truth |

Note: These four metrics cover the full RAG pipeline. Faithfulness and answer relevance evaluate the generation stage. Context precision and context recall evaluate the retrieval stage. You need both sides to pinpoint where failures occur.

--

### Metric Relationships

```
                  Retrieval Quality
                 ┌─────────────────┐
                 │ Context Precision│ (Are retrieved docs useful?)
                 │ Context Recall   │ (Are all needed docs found?)
                 └────────┬────────┘
                          │
                          ▼
                Generation Quality
                 ┌─────────────────┐
                 │ Faithfulness     │ (Is answer grounded?)
                 │ Answer Relevance │ (Does it answer the Q?)
                 └─────────────────┘
```

Note: If context recall is low, your retriever is missing relevant documents. If context precision is low, you are stuffing irrelevant documents. If faithfulness is low, the LLM is hallucinating despite having the right context. Each metric points to a different fix.

---

## Creating RAG Evaluation Datasets

```python
lf.create_dataset(name="rag-eval-set")

lf.create_dataset_item(
    dataset_name="rag-eval-set",
    input={
        "question": "What is the refund policy?"
    },
    expected_output="Full refunds within 30 days.",
    metadata={
        "ground_truth_contexts": [
            "Our refund policy allows full refunds "
            "within 30 days of purchase.",
            "Refund requests must include the "
            "original receipt.",
        ]
    },
)
```

Note: For RAG evaluation, include ground_truth_contexts in the metadata. These are the documents that should be retrieved for this question. You need them to compute context recall -- did the retriever find these specific documents?

---

## LLM-as-Judge for RAG

--

### Faithfulness Evaluator

```python
@observe(name="faithfulness_judge")
def evaluate_faithfulness(answer: str,
                          context: str) -> float:
    response = openai.chat.completions.create(
        model="gpt-4o", temperature=0,
        messages=[{"role": "system", "content": """
You evaluate whether an answer is faithful to the context.
Faithful means every claim in the answer is supported by
the context. No made-up information.

Score 1.0 = fully faithful (all claims supported)
Score 0.5 = partially faithful (some unsupported claims)
Score 0.0 = unfaithful (major claims not in context)

Return ONLY a number: 0.0, 0.5, or 1.0"""},
            {"role": "user", "content": f"""
Context: {context}

Answer: {answer}

Faithfulness score:"""}],
    )
    return float(response.choices[0].message.content.strip())
```

Note: Faithfulness is the most critical RAG metric. A hallucinated answer that sounds confident is worse than no answer. This evaluator checks whether every claim in the answer is actually supported by the retrieved context.

--

### Answer Relevance Evaluator

```python
@observe(name="relevance_judge")
def evaluate_relevance(question: str,
                       answer: str) -> float:
    response = openai.chat.completions.create(
        model="gpt-4o", temperature=0,
        messages=[{"role": "system", "content": """
You evaluate whether an answer is relevant to the question.
Relevant means the answer directly addresses what was asked.

Score 1.0 = directly answers the question
Score 0.5 = partially relevant
Score 0.0 = irrelevant or off-topic

Return ONLY a number: 0.0, 0.5, or 1.0"""},
            {"role": "user", "content": f"""
Question: {question}

Answer: {answer}

Relevance score:"""}],
    )
    return float(response.choices[0].message.content.strip())
```

Note: Answer relevance is simpler than faithfulness. It checks whether the answer actually addresses the question, regardless of whether the information is correct. An answer about shipping when the user asked about refunds scores 0.

---

## Running RAG Evaluation

```python
from langfuse import Evaluation

dataset = lf.get_dataset("rag-eval-set")

def rag_task(item):
    return rag_pipeline(item.input["question"])

def eval_faithfulness(*, output, metadata, **kwargs):
    context = "\n".join(metadata.get("ground_truth_contexts", []))
    score = evaluate_faithfulness(output, context)
    return Evaluation(name="faithfulness", value=score)

def eval_relevance(*, input, output, **kwargs):
    score = evaluate_relevance(input["question"], output)
    return Evaluation(name="relevance", value=score)

def eval_context_recall(*, output, metadata, **kwargs):
    gt_contexts = metadata.get("ground_truth_contexts", [])
    docs = retrieve(metadata.get("question", ""))
    context = "\n".join(d["text"] for d in docs)
    recall = sum(1 for gt in gt_contexts
                 if gt[:50] in context) / len(gt_contexts)
    return Evaluation(name="context_recall", value=recall)

lf.run_experiment(
    name="rag-v1",
    data=dataset.items,
    task=rag_task,
    evaluators=[eval_faithfulness, eval_relevance,
                eval_context_recall],
)
```

Note: This runs the full evaluation pipeline using run_experiment(). Each dataset item goes through RAG, then gets scored by the evaluator functions. Evaluators receive keyword args (input, output, expected_output, metadata) and return Evaluation objects. Results appear in Langfuse grouped by the experiment name.

---

## .NET: RAG Tracing Code

```csharp
async Task<string> RagPipeline(string question)
{
    using (var trace = source.StartActivity("rag_pipeline"))
    {
    trace?.SetTag("langfuse.trace.input", question);
    trace?.SetTag("langfuse.trace.tags",
        "[\"rag\",\"eval\"]");

    // Retriever span
    List<string> contexts;
    using (var span = source.StartActivity("retriever"))
    {
        span?.SetTag("langfuse.span.input", question);
        contexts = await SearchDocumentsAsync(question);
        span?.SetTag("langfuse.span.output",
            JsonSerializer.Serialize(contexts));
    }

    // Generation (auto-traced via OTEL)
    var prompt = $"Context:\n{string.Join("\n", contexts)}"
        + $"\n\nQuestion: {question}";
    var response = await chat.CompleteChatAsync([
        new SystemChatMessage("Answer using the context."),
        new UserChatMessage(prompt),
    ]);

    var answer = response.Value.Content[0].Text;
    trace?.SetTag("langfuse.trace.output", answer);
    return answer;
    }
}
```

Note: The .NET pattern mirrors Python. The retriever gets its own Activity span with input and output. The generation is auto-captured by the Azure.AI.OpenAI OTEL integration. Tags group and filter traces in the UI.

---

## Bonus: LangGraph Agent with Tool-Calling

--

### Tracing Agents in Langfuse

```python
from langfuse import observe
from langfuse.openai import openai

@observe()
def agent_loop(question: str) -> str:
    messages = [
        {"role": "system", "content": "Use tools to help."},
        {"role": "user", "content": question},
    ]

    while True:
        response = openai.chat.completions.create(
            model="gpt-4o",
            messages=messages,
            tools=tool_definitions,
        )
        msg = response.choices[0].message

        if msg.tool_calls:
            messages.append(msg)
            for tc in msg.tool_calls:
                result = execute_tool(tc)
                messages.append({
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "content": result,
                })
        else:
            return msg.content
```

Note: Agent traces are especially valuable because agents make multiple LLM calls with tool invocations between them. Without tracing, debugging an agent that made 5 tool calls before answering is nearly impossible. With Langfuse, you see every step.

--

### Agent Trace in Langfuse

```
Trace: agent_loop
 ├── Generation: gpt-4o (tool_call: search_docs)
 │    Output: tool_call("search_docs", {"q": "refund"})
 │
 ├── Span: execute_tool("search_docs")
 │    Output: [3 documents]
 │
 ├── Generation: gpt-4o (tool_call: lookup_policy)
 │    Output: tool_call("lookup_policy", {"id": "REF-01"})
 │
 ├── Span: execute_tool("lookup_policy")
 │    Output: "30-day full refund..."
 │
 └── Generation: gpt-4o (final answer)
      Output: "Our refund policy allows..."
      Total tokens: 3,450
      Total cost: $0.021
```

Note: This trace shows three LLM calls and two tool executions. You can see exactly why the agent made each decision, what data it retrieved, and how it composed the final answer. The total cost across all calls is aggregated at the trace level.

---

## Results in Langfuse

### What the Dashboard Shows

```
RAG Evaluation Results
━━━━━━━━━━━━━━━━━━━━━━

Run: rag-v1
Items: 25

Metric          │ Avg   │ Min  │ Max  │ Pass Rate
────────────────│───────│──────│──────│──────────
Faithfulness    │ 0.88  │ 0.50 │ 1.00 │ 84%
Relevance       │ 0.94  │ 0.50 │ 1.00 │ 92%
Context Recall  │ 0.76  │ 0.00 │ 1.00 │ 72%
```

Note: Context recall at 0.76 tells us the retriever is missing relevant documents 24% of the time. That is the biggest bottleneck. Improving retrieval (better embeddings, hybrid search, reranking) will have more impact than tuning the generation prompt.

--

### Iterating Based on Results

```
Low context recall → Improve retriever
  - Try hybrid search (vector + keyword)
  - Increase top-k
  - Better chunking strategy
  - Reranking with a cross-encoder

Low faithfulness → Improve generation
  - Stronger "only use provided context" instructions
  - Add "say I don't know if unsure" instruction
  - Switch to a less creative temperature
  - Try a stronger model

Low relevance → Improve prompt
  - Better question understanding
  - Clearer output format instructions
```

Note: This is the power of multi-dimensional evaluation. Instead of a vague "the RAG is not working well," you get actionable insights about which stage to fix. Run evaluations after each change to verify improvement.

---

## Wrap-Up

--

### What We Covered Today

| Module | Key Skill |
|---|---|
| 1. Introduction | Langfuse architecture and setup |
| 2. Tracing | Instrument Python and .NET apps |
| 3. Prompt Management | Version and deploy prompts externally |
| 4. Fallback Strategy | Build resilient prompt fetching |
| 5. Model Selection | Choose models and parameters wisely |
| 6. Evaluation | Create datasets and run experiments |
| 7. RAG Evaluation | Evaluate retrieval and generation quality |

Note: We have gone from zero to a complete LLM observability and evaluation workflow. You can now trace your apps, manage prompts, handle failures, pick the right models, and measure quality systematically.

--

### Next Steps

1. **Instrument your app** -- add tracing to your existing LLM calls
2. **Externalize prompts** -- move at least one prompt to Langfuse
3. **Create a golden dataset** -- start with 20-30 curated examples
4. **Run your first evaluation** -- compare two prompt versions
5. **Set up fallback** -- ensure your app survives Langfuse downtime
6. **Monitor in production** -- track scores and costs over time

Note: Don't try to do everything at once. Start with tracing -- it gives immediate value with minimal effort. Then add prompt management for your most-changed prompt. Build evaluation gradually as you identify quality issues.

--

### Resources

- Langfuse Docs: [langfuse.com/docs](https://langfuse.com/docs)
- Python SDK: `pip install langfuse`
- .NET OTEL: `Langfuse.OpenTelemetry` NuGet package
- Course examples: `examples/` directory in this repo
- Langfuse GitHub: [github.com/langfuse/langfuse](https://github.com/langfuse/langfuse)

Note: The Langfuse docs are excellent and include cookbooks for common patterns. The examples directory in this repo has runnable code for everything we covered today.

---

## Q&A

### Questions?

Thank you for attending!

Note: Open the floor for questions. Common questions include: How does Langfuse compare to LangSmith? (Open-source, self-hosted, no vendor lock-in.) Can I use Langfuse with non-OpenAI models? (Yes, any LLM via REST API or OTEL.) What about data privacy? (Self-hosted means your data stays in your infrastructure.)
