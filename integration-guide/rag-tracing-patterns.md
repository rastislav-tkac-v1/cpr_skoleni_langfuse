# RAG Pipeline Tracing Patterns

How to trace Retrieval-Augmented Generation (RAG) pipelines in Langfuse for full observability.

## Trace Structure

A well-traced RAG pipeline produces this hierarchy in Langfuse:

```
TRACE: rag-query (name, user_id, session_id)
├── SPAN: retrieve
│   ├── input: "What is the VPN policy?"
│   ├── output: [doc-001, doc-006] (retrieved doc IDs)
│   └── metadata: {top_k: 3, scores: [0.92, 0.87, 0.73]}
├── SPAN: augment
│   ├── input: query + retrieved docs
│   └── output: formatted prompt with context
└── GENERATION: generate
    ├── input: messages array
    ├── output: "According to the VPN policy..."
    ├── model: gpt-4o
    └── usage: {input_tokens: 850, output_tokens: 200}
```

## Python Pattern

```python
from langfuse.decorators import observe, langfuse_context

@observe()
def retrieve(query: str, vector_store, top_k: int = 3):
    results = vector_store.search(query, top_k=top_k)
    langfuse_context.update_current_observation(
        input=query,
        output=[r["id"] for r in results],
        metadata={
            "top_k": top_k,
            "scores": [r["score"] for r in results],
        },
    )
    return results

@observe()
def augment(query: str, documents: list) -> list:
    context = "\n\n".join(
        f"[{doc['title']}]: {doc['content']}"
        for doc in documents
    )
    messages = [
        {"role": "system", "content": f"Answer based on this context:\n\n{context}"},
        {"role": "user", "content": query},
    ]
    langfuse_context.update_current_observation(
        input={"query": query, "doc_count": len(documents)},
        output=messages,
    )
    return messages

@observe(as_type="generation")
def generate(messages: list, client, model: str):
    response = client.chat.completions.create(model=model, messages=messages)
    result = response.choices[0].message.content
    langfuse_context.update_current_observation(
        model=model,
        usage={
            "input": response.usage.prompt_tokens,
            "output": response.usage.completion_tokens,
        },
    )
    return result

@observe()
def rag_pipeline(query: str, vector_store, client, model: str):
    langfuse_context.update_current_trace(
        name="rag-query",
        metadata={"pipeline_version": "1.0"},
    )
    docs = retrieve(query, vector_store)
    messages = augment(query, docs)
    return generate(messages, client, model)
```

## .NET Pattern (OTEL)

```csharp
private static readonly ActivitySource Source = new("RagApp");

public async Task<string> RunPipeline(string query)
{
    using var traceActivity = Source.StartActivity("rag-query");
    traceActivity?.SetTag("langfuse.trace.name", "rag-query");
    traceActivity?.SetTag("langfuse.trace.input", query);

    // Retrieve
    using var retrieveActivity = Source.StartActivity("retrieve");
    retrieveActivity?.SetTag("langfuse.span.input", query);
    var results = await _vectorStore.SearchAsync(query, topK: 3);
    retrieveActivity?.SetTag("langfuse.span.output",
        JsonSerializer.Serialize(results.Select(r => r.Id)));
    retrieveActivity?.SetTag("langfuse.span.metadata",
        JsonSerializer.Serialize(new { top_k = 3, scores = results.Select(r => r.Score) }));

    // Augment
    using var augmentActivity = Source.StartActivity("augment");
    var messages = BuildPrompt(query, results);
    augmentActivity?.SetTag("langfuse.span.output",
        JsonSerializer.Serialize(new { doc_count = results.Count }));

    // Generate
    using var generateActivity = Source.StartActivity("generate");
    generateActivity?.SetTag("gen_ai.system", "az.ai.openai");
    generateActivity?.SetTag("gen_ai.request.model", _deploymentName);

    var response = await _chatClient.CompleteChatAsync(messages);

    generateActivity?.SetTag("gen_ai.response.model", response.Value.Model);
    generateActivity?.SetTag("gen_ai.usage.input_tokens",
        response.Value.Usage.InputTokenCount);
    generateActivity?.SetTag("gen_ai.usage.output_tokens",
        response.Value.Usage.OutputTokenCount);

    var answer = response.Value.Content[0].Text;
    traceActivity?.SetTag("langfuse.trace.output", answer);

    return answer;
}
```

## Key Metadata to Capture

| Step | Metadata | Why |
|------|----------|-----|
| Retrieve | doc IDs, similarity scores, top_k | Debug retrieval quality |
| Retrieve | search latency | Performance monitoring |
| Augment | document count, total context length | Detect context stuffing |
| Generate | model, token usage | Cost tracking |
| Generate | temperature, other params | Reproducibility |
| Pipeline | pipeline version | Track changes over time |

## Evaluation Integration

Once your RAG pipeline is traced, you can evaluate it by:

1. Creating a Langfuse dataset with questions + expected answers + ground truth context IDs
2. Running each dataset item through the pipeline (each run creates a trace)
3. Scoring each trace with evaluators:
   - **Context relevance**: Do retrieved docs match ground truth?
   - **Faithfulness**: Is the answer grounded in retrieved context?
   - **Answer relevance**: Does the answer address the question?

See `examples/python/08_rag_evaluation.py` for a complete implementation.
