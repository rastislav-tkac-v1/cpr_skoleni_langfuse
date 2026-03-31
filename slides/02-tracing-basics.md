# Tracing Basics

### Module 2: Understanding and Implementing LLM Traces

Note: Tracing is the foundation of everything in Langfuse. Every prompt evaluation, every cost calculation, every debugging session starts with a trace. Let's understand the anatomy first, then implement it in both Python and .NET.

---

## Trace Anatomy

```
Trace (top-level unit, represents one user interaction)
 │
 ├── Span: "preprocessing"
 │    └── Event: "input_validated"
 │
 ├── Generation: "gpt-4o chat completion"    ← LLM call
 │    ├── model: "gpt-4o"
 │    ├── input: [messages]
 │    ├── output: "assistant response"
 │    ├── tokens: { prompt: 150, completion: 80 }
 │    └── cost: $0.0023
 │
 └── Span: "postprocessing"
      └── Event: "response_formatted"
```

Note: A trace is the top-level container. It holds observations, which come in three types: spans, generations, and events. Spans represent units of work with duration. Generations are specifically for LLM calls and capture model, tokens, and cost. Events are point-in-time markers.

--

## Observation Types

| Type | Purpose | Has Duration | Example |
|---|---|---|---|
| **Span** | Generic unit of work | Yes | Document retrieval, preprocessing |
| **Generation** | LLM API call | Yes | GPT-4o completion, embedding call |
| **Event** | Point-in-time marker | No | Cache hit, validation passed |

Note: The key distinction is that generations automatically capture LLM-specific metadata like token counts, model name, and cost. Spans are for everything else that has a start and end. Events are instant markers.

---

## Integration Paths

| Approach | Language | Mechanism |
|---|---|---|
| Python SDK | Python | `@observe` decorator, drop-in OpenAI client |
| OpenTelemetry | .NET / Any | Standard OTLP exporter → Langfuse endpoint |
| REST API | Any | Direct HTTP calls to `/api/public/ingestion` |

Note: Python has the richest SDK with decorators that auto-capture everything. .NET uses the OpenTelemetry standard, which means you get Langfuse tracing alongside your existing OTEL setup. The REST API is the escape hatch for any language.

--

## Authentication

Both SDKs use the same three environment variables:

```bash
export LANGFUSE_PUBLIC_KEY="pk-lf-..."
export LANGFUSE_SECRET_KEY="sk-lf-..."
export LANGFUSE_HOST="http://localhost:3000"
```

- Python SDK reads them automatically
- .NET OTEL exporter reads them automatically
- REST API: use Basic auth (`public_key:secret_key` base64-encoded)

Note: Set these in your shell profile or .env file. Both SDKs auto-detect them. For the REST API, you build a Basic auth header from the public and secret keys.

---

## Python: Basic Tracing

--

### The @observe Decorator

```python
from langfuse import observe
from langfuse.openai import openai  # drop-in replacement

@observe()
def answer_question(question: str) -> str:
    response = openai.chat.completions.create(
        model="gpt-4o",
        max_completion_tokens=300,
        messages=[
            {"role": "system", "content": "Be concise."},
            {"role": "user", "content": question},
        ],
    )
    return response.choices[0].message.content
```

Note: Two things happening here. First, the @observe decorator wraps this function as a trace. Second, we import openai from langfuse.openai instead of the regular openai package. This drop-in replacement automatically logs every LLM call as a generation inside the current trace. Zero config beyond the env vars.

--

### What Gets Captured Automatically

With the drop-in `langfuse.openai` client:

- Model name and parameters ✓
- Input messages ✓
- Output completion ✓
- Token counts (prompt + completion) ✓
- Latency ✓
- Cost (based on Langfuse model pricing) ✓

Note: The drop-in replacement intercepts the OpenAI client and sends all call metadata to Langfuse asynchronously. There is no performance impact on your LLM calls.

---

## .NET: Basic Tracing with OpenTelemetry

--

### NuGet Setup

```xml
<PackageReference Include="Azure.AI.OpenAI" Version="2.*" />
<PackageReference Include="Langfuse.OpenTelemetry" Version="1.*" />
```

Note: The Langfuse.OpenTelemetry package wraps the standard OTLP exporter and handles auth and endpoint configuration automatically from environment variables.

--

### OTEL Exporter Setup

```csharp
using OpenTelemetry;
using OpenTelemetry.Trace;
using Langfuse.OpenTelemetry;

var source = new ActivitySource("MyApp.AI");

var tracerProvider = Sdk.CreateTracerProviderBuilder()
    .AddSource("MyApp.AI")
    .AddLangfuseExporter()  // reads env vars automatically
    .Build();
```

Reads from environment variables:
- `LANGFUSE_PUBLIC_KEY`
- `LANGFUSE_SECRET_KEY`
- `LANGFUSE_BASE_URL`

Note: Three lines to set up tracing to Langfuse. The AddLangfuseExporter extension method handles the OTLP endpoint, Basic auth, and protocol configuration. See `shared/LangfuseClient.cs` for the full implementation.

--

### Making a Traced Call

```csharp
var chat = client.GetChatClient("gpt-5.4-mini");

// Create a span — disposed at the end of the block
using (var activity = LangfuseClient.Source.StartActivity("chat"))
{
    // Set gen_ai attributes so Langfuse shows model details
    LangfuseClient.SetGenerationAttributes(activity,
        model: "gpt-5.4-mini", input: userMessage);

    var response = await chat.CompleteChatAsync(
        [new UserChatMessage(userMessage)]);

    // Record output and token usage on the span
    LangfuseClient.SetGenerationAttributes(activity,
        model: "gpt-5.4-mini",
        output: response.Value.Content[0].Text,
        inputTokens: response.Value.Usage.InputTokenCount,
        outputTokens: response.Value.Usage.OutputTokenCount);
} // span ends here → exported to Langfuse
```

Note: The `using` block scopes the Activity. When the block ends, the span is closed and the Langfuse exporter sends it. The `SetGenerationAttributes` helper sets `gen_ai.*` tags that Langfuse reads to populate generation details in the UI.

---

## Deep Dive: Spans vs Generations vs Events

--

### When to Use Each

**Span** -- wrap any operation that has a start and end:
- Database queries
- Document retrieval
- Data preprocessing
- External API calls

**Generation** -- specifically for LLM calls (auto-created by SDK integrations)

**Event** -- log a point-in-time fact:
- Cache hit/miss
- Validation result
- Branch decision in your logic

Note: In practice, spans and events are what you create manually. Generations are typically created automatically by the SDK integrations. If you call an LLM via a non-integrated client, you would create a generation manually.

---

## Nesting Observations

--

### Python: Nested @observe

```python
@observe()
def rag_pipeline(question: str) -> str:
    docs = retrieve_documents(question)
    return generate_answer(question, docs)

@observe()
def retrieve_documents(query: str) -> list[str]:
    # This becomes a child span of rag_pipeline
    results = vector_db.search(query, top_k=3)
    return [r.text for r in results]

@observe()
def generate_answer(q: str, docs: list[str]) -> str:
    context = "\n".join(docs)
    return openai.chat.completions.create(
        model="gpt-4o",
        messages=[{"role": "user", "content": f"{context}\n\n{q}"}],
    ).choices[0].message.content
```

Note: The @observe decorator automatically nests. When rag_pipeline calls retrieve_documents, Langfuse knows the second is a child of the first. This gives you a tree view in the UI showing exactly how your pipeline executed.

--

### .NET: Nested Spans with ActivitySource

```csharp
var source = new ActivitySource("MyApp.Rag");

async Task<string> RagPipeline(string question)
{
    using (var trace = source.StartActivity("rag_pipeline"))
    {
        var docs = await RetrieveDocuments(question);
        return await GenerateAnswer(question, docs);
    }
}

async Task<List<string>> RetrieveDocuments(string query)
{
    using (var span = source.StartActivity("retrieve_docs"))
    {
        span?.SetTag("langfuse.span.input", query);
        // ... vector search
        return results;
    }
}
```

Note: In .NET, you use System.Diagnostics.ActivitySource to create spans. The `using` block defines the span's lifetime — it ends when the block exits. Child activities are automatically parented to the current activity.

---

## Adding Metadata, Tags & User IDs

--

### Python

```python
from langfuse import observe, get_client

@observe()
def handle_request(user_id: str, question: str):
    get_client().update_current_trace(
        user_id=user_id,
        tags=["production", "v2"],
        metadata={"source": "web", "region": "eu"},
        session_id="session-abc-123",
    )
    return answer_question(question)
```

Note: get_client() gives you access to the current trace inside any @observe-decorated function. You can set user_id for per-user analytics, tags for filtering, metadata for arbitrary key-value pairs, and session_id to group multiple traces into a conversation.

--

### .NET

```csharp
using (var activity = source.StartActivity("handle_request"))
{
    // Langfuse-specific attributes via OTEL tags
    activity?.SetTag("langfuse.trace.user_id", userId);
    activity?.SetTag("langfuse.trace.session_id", "sess-123");
    activity?.SetTag("langfuse.trace.tags", "[\"prod\",\"v2\"]");
    activity?.SetTag("langfuse.trace.metadata",
        JsonSerializer.Serialize(new { source = "web" }));
}
```

Note: In the .NET OTEL integration, you set Langfuse-specific attributes using the langfuse.* tag prefix. The Langfuse exporter recognizes these and maps them to the appropriate Langfuse fields. Tags and metadata must be JSON-serialized strings.

---

## Scoring Traces

Scores attach quality signals to traces for analysis and filtering.

| Score Type | Example | Source |
|---|---|---|
| **User feedback** | Thumbs up/down | End user action |
| **Programmatic** | Regex match, JSON valid | Your code |
| **LLM-as-judge** | Relevance 0-1 | Evaluator LLM |
| **Human review** | Quality 1-5 | Annotation queue |

Note: Scores are how you close the feedback loop. You can attach multiple scores to a single trace. Use them to filter traces in the UI, track quality over time, and power evaluations.

--

### Python: Scoring

```python
from langfuse import observe, get_client

@observe()
def handle_and_score(question: str) -> str:
    answer = answer_question(question)

    # Score the current trace
    get_client().score_current_trace(
        name="user_feedback",
        value=1,           # numeric or boolean
        comment="User clicked thumbs up",
    )

    get_client().score_current_trace(
        name="has_citation",
        value="yes" in answer.lower(),
    )
    return answer
```

Note: score_current_trace attaches a score to the active trace. You can call it multiple times with different score names. Numeric scores are great for aggregation, boolean for pass/fail checks.

--

### .NET: Scoring via REST API

```csharp
// After the trace completes, score it via REST
var score = new {
    traceId = activity?.TraceId.ToString(),
    name = "user_feedback",
    value = 1,
    comment = "Thumbs up"
};

var json = JsonSerializer.Serialize(score);
var content = new StringContent(
    json, Encoding.UTF8, "application/json");

// Basic auth: base64(publicKey:secretKey)
client.DefaultRequestHeaders.Authorization =
    new AuthenticationHeaderValue("Basic", authToken);

await client.PostAsync(
    $"{langfuseHost}/api/public/scores", content);
```

Note: The .NET OTEL exporter does not have a built-in scoring method, so you use the REST API directly. The trace ID comes from the Activity's TraceId. Make sure to flush the OTEL exporter before scoring so the trace exists in Langfuse.

---

## What You See in the UI

After tracing, open **localhost:3000** and explore:

- **Traces** list with latency, cost, scores
- **Trace detail** with observation tree
- **Token usage** breakdown per generation
- **Metadata** and **tags** for filtering
- **Session view** for multi-turn conversations

Note: Take a few minutes to run the example code and explore the traces in the Langfuse UI. Click into a trace to see the full observation tree, input/output at each step, and token counts. This is the core debugging experience.

---

## Key Takeaways

1. **Trace** = top-level container for one request
2. **Observations** = Span (work), Generation (LLM), Event (marker)
3. Python: `@observe` + drop-in OpenAI client = zero effort
4. .NET: OTEL exporter + Activity Source = standard approach
5. Always add **user_id**, **tags**, **metadata** for production debugging
6. **Score** traces to track quality over time

Note: These patterns will recur throughout the rest of the course. Make sure you are comfortable with basic tracing before we move on to prompt management.

---

## Next: Prompt Management →

Note: Now that we can see what our LLM apps are doing, let's learn how to manage the prompts that drive them.
