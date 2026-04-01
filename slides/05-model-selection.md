# Model Selection

### Module 5: Choosing the Right Model and Parameters

Note: Picking the right model and configuring its parameters correctly is one of the highest-leverage decisions you make. This module covers the Azure OpenAI model landscape, key parameters, and how to use Langfuse to compare model performance.

---

## Azure OpenAI Model Families (2026)

--

### GPT Series (Chat & Completion)

| Model | Strengths | Context | Cost |
|---|---|---|---|
| **GPT-5.4** | Latest flagship, best quality | 1M | $$$$ |
| **GPT-5.4-pro** | Extended thinking, hardest tasks | 1M | $$$$$ |
| **GPT-5.4-mini** | Fast, great quality/cost ratio | 400K | $$ |
| **GPT-5.4-nano** | Cheapest, simple tasks | 400K | $ |
| **GPT-4.1** | Previous gen, proven stable | 1M | $$$ |
| **GPT-4.1-mini** | Previous gen, budget option | 1M | $ |
| **GPT-4.1-nano** | Previous gen, cheapest | 128K | $ |

Check your actual Azure OpenAI deployment for exact context limits — they may differ from the base model specs.

Note: The GPT-5.x family and GPT-4.1 both support 1M context (except 4.1-nano at 128K). However, your Azure deployment may have lower limits depending on the region and quota. Always verify in the Azure portal. For most production workloads, GPT-5.4-mini offers the best quality-to-cost ratio.

--

### Specialized Variants

| Variant | Purpose | Available for |
|---|---|---|
| **-chat** | Optimized for conversation | GPT-5.x |
| **-codex** | Optimized for code generation | GPT-5.x |
| **-codex-max** | Extended code generation | GPT-5.1 |
| **-pro** | Extended thinking for hard tasks | GPT-5.4 |

Note: Choose the variant that matches your use case. For RAG and Q&A, the base or chat variant is best. For code generation tasks, codex variants perform significantly better.

--

### Decision Matrix

```
                    Quality
                      ▲
                      │
            5.4-pro   │   5.4
          (hardest    │  (flagship)
           tasks)     │
                      │
          ────────────┼──────────── ▶ Cost
                      │
           5.4-nano   │  5.4-mini
           4.1-nano   │  4.1-mini
          (simplest   │  (everyday)
           tasks)     │
                      │
                    Speed
```

Note: Map your use case onto this matrix. Most production workloads should start with GPT-5.4-mini and upgrade only when quality is insufficient. Use nano for simple classification/extraction. Use pro only for genuinely hard reasoning tasks.

---

## Metaparameters

--

### Temperature

Controls randomness of output.

| Value | Behavior | Use Case |
|---|---|---|
| **0.0** | Deterministic, focused | Classification, extraction, code |
| **0.3-0.5** | Slightly creative | Q&A, summarization |
| **0.7-1.0** | More varied | Creative writing, brainstorming |
| **>1.0** | Very random | Rarely useful in production |

```python
response = openai.chat.completions.create(
    model="gpt-5.4-mini",
    temperature=0.0,  # for classification
    messages=[...]
)
```

Note: Temperature 0 does not mean truly deterministic -- there can still be minor variations. But it minimizes randomness and is the right choice for any task where consistency matters. Start at 0 and increase only if outputs feel too rigid.

--

### top_p (Nucleus Sampling)

Alternative to temperature -- limits token pool.

| Value | Effect |
|---|---|
| **1.0** | Consider all tokens (default) |
| **0.9** | Consider top 90% probability mass |
| **0.5** | Very focused, less diverse |

> **Rule:** Adjust **temperature** OR **top_p**, not both.

Note: top_p and temperature both control randomness but through different mechanisms. The OpenAI docs recommend adjusting one and leaving the other at default. In practice, temperature is more intuitive and more commonly used.

--

### max_completion_tokens

Limits output length. Critical for cost control.

```python
# Standard models
response = openai.chat.completions.create(
    model="gpt-5.4-mini",
    max_completion_tokens=500,  # cap output length
    messages=[...]
)

# Reasoning models (o-series)
response = openai.chat.completions.create(
    model="o3-mini",
    max_completion_tokens=2000,  # includes reasoning
    messages=[...]
)
```

Note: Use max_completion_tokens for all models. For reasoning models, this includes both the internal reasoning tokens and the visible output. Set this based on your expected output length plus a buffer.

--

### Frequency & Presence Penalty

| Parameter | Effect | Range |
|---|---|---|
| **frequency_penalty** | Penalizes tokens by how often they appeared | -2.0 to 2.0 |
| **presence_penalty** | Penalizes tokens that appeared at all | -2.0 to 2.0 |

- Positive values = reduce repetition
- Useful for long-form generation
- Usually leave at 0 for short outputs

Note: These parameters help with repetitive outputs in long-form generation. For most API use cases with short responses, the defaults are fine. If your model keeps repeating itself, try frequency_penalty of 0.3-0.5.

---

## When to Tune What

| Task | Temperature | max_completion_tokens | Model |
|---|---|---|---|
| Classification | 0.0 | 10 | GPT-5.4-nano |
| Data extraction | 0.0 | 500 | GPT-5.4-mini |
| Q&A (factual) | 0.0-0.3 | 300 | GPT-5.4-mini |
| Summarization | 0.3 | 500 | GPT-5.4-mini |
| Creative writing | 0.7-0.9 | 2000 | GPT-5.4 |
| Code generation | 0.0 | 2000 | GPT-5.4-codex |
| Math / logic | 0.0 | 4000 | GPT-5.4-pro |

Note: This table is a starting point, not gospel. The key pattern: low temperature for precision tasks, higher for creative tasks. Cheaper models for simple tasks, reasoning models for complex multi-step logic.

---

## Extended Thinking (GPT-5.4-pro)

--

### What Makes It Different?

- Uses internal **chain-of-thought** before answering
- Consumes **reasoning tokens** (not visible but billed)
- Better at math, logic, code, and multi-step problems
- Controls thinking depth via `reasoning_effort`
- Significantly higher cost and latency

Note: GPT-5.4-pro thinks before it answers. This thinking uses tokens you pay for but don't see in the output. The trade-off is higher cost and latency for significantly better performance on complex tasks. Previous o-series models (o1, o3, o4-mini) used the same pattern.

--

### reasoning_effort Parameter

```python
response = openai.chat.completions.create(
    model="gpt-5.4-pro",
    reasoning_effort="medium",  # low | medium | high
    messages=[
        {"role": "user",
         "content": "Solve: 2x^2 + 3x - 5 = 0"}
    ],
)
```

| Level | Reasoning Tokens | Quality | Latency | Cost |
|---|---|---|---|---|
| **low** | Few | Good for simple tasks | Fast | $ |
| **medium** | Moderate | Balanced | Medium | $$ |
| **high** | Many | Best for hard tasks | Slow | $$$ |

Note: reasoning_effort controls how much the model thinks. Start with medium and only go to high for genuinely hard problems. Low is often sufficient for straightforward reasoning tasks and saves significant cost.

--

### .NET: Extended Thinking

```csharp
var client = new AzureOpenAIClient(
    new Uri(endpoint), new ApiKeyCredential(key));
var chat = client.GetChatClient("gpt-5.4-pro");

var options = new ChatCompletionOptions
{
    ReasoningEffort = ChatReasoningEffort.Medium,
    MaxOutputTokenCount = 2000,
};

var response = await chat.CompleteChatAsync(
    [new UserChatMessage("Solve: 2x^2 + 3x - 5 = 0")],
    options);
```

Note: In the Azure.AI.OpenAI SDK, reasoning_effort maps to the ReasoningEffort property on ChatCompletionOptions. Use the ChatReasoningEffort enum values: Low, Medium, High.

---

## Verbosity Control

### System Prompt Patterns

```
❌ "Answer the user's question."
   → Model decides length (often too long)

✅ "Answer in 1-2 sentences."
   → Concise output, lower cost

✅ "Respond with only the category name."
   → Minimal tokens for classification

✅ "Output valid JSON only. No explanation."
   → Structured output, no fluff
```

Note: The system prompt is your first tool for controlling output length and format. Be explicit about what you want. "Be concise" is vague; "Answer in 1-2 sentences" is actionable. This reduces tokens and cost more effectively than max_completion_tokens alone.

---

## Practical Heuristics

--

### Start Cheap, Upgrade When Needed

```
1. Prototype with GPT-5.4-mini (great quality, low cost)
2. If quality insufficient → try GPT-5.4 (flagship)
3. For code tasks → try GPT-5.4-codex
4. For hard reasoning → try GPT-5.4-pro (medium effort)
5. If still failing → GPT-5.4-pro (high effort)
6. For simple tasks → downgrade to GPT-5.4-nano
```

Note: This is the most practical advice in this module. Don't start with the most expensive model. Start cheap and upgrade based on measured quality differences. Langfuse helps you measure those differences.

--

### Cost Estimation

```
Tokens per request (rough estimates):
- Classification:  ~200 input + ~10 output   = ~210
- Q&A:             ~500 input + ~200 output   = ~700
- Summarization:   ~2000 input + ~500 output  = ~2500
- RAG:             ~4000 input + ~500 output   = ~4500

At 1000 requests/day:
             | nano     | mini     | flagship | pro
  Class.     | ~$0.01   | ~$0.03   | ~$0.50   | ~$2.00
  RAG        | ~$0.20   | ~$0.67   | ~$11     | ~$45
```

Note: These are rough estimates but they illustrate why model selection matters at scale. The difference between nano and pro can be 200x. Use Langfuse cost tracking to get exact numbers for your workload, and use prompt caching to reduce these costs further.

---

## Using Langfuse to Compare Models

--

### Filter Traces by Model

In the Langfuse UI:

1. Go to **Traces** view
2. Filter by **Model** in the generation details
3. Compare **latency**, **cost**, and **scores**

Or use tags to mark experiments:

```python
from langfuse import observe, get_client

@observe()
def answer(question: str, model: str):
    get_client().update_current_trace(
        tags=[f"model:{model}"],
        metadata={"model": model},
    )
    return openai.chat.completions.create(
        model=model,
        messages=[...],
    ).choices[0].message.content
```

Note: Tag your traces with the model name so you can filter and compare in the dashboard. Run the same questions through different models and compare quality scores, latency, and cost side by side.

--

### Dashboard Comparison

```
Model            | Avg Latency | Avg Cost | Avg Score
─────────────────|─────────────|──────────|──────────
gpt-5.4          | 1.2s        | $0.012   | 0.95
gpt-5.4-mini     | 0.4s        | $0.001   | 0.88
gpt-5.4-nano     | 0.2s        | $0.0003  | 0.78
gpt-5.4-pro (med)| 3.5s        | $0.025   | 0.97
gpt-4.1-mini     | 0.5s        | $0.001   | 0.84
```

**Question:** Is the 7% quality improvement worth 12x the cost?

Note: This is the kind of data-driven decision Langfuse enables. Without it, you are guessing. With it, you can make informed trade-offs between quality, cost, and latency. We will build this comparison in the evaluation module.

---

## Key Takeaways

1. **GPT-5.4-mini** is the default choice for most tasks
2. **GPT-5.4** when mini's quality is insufficient
3. **GPT-5.4-pro** for complex reasoning, math, hard problems
4. **GPT-5.4-codex** for code generation tasks
5. **Temperature 0** for deterministic tasks
6. Control verbosity via **system prompt**, not just max_completion_tokens
7. **Start with mini**, upgrade based on measured quality
8. Use Langfuse to **compare models** with real data

Note: Model selection is not a one-time decision. As new models launch and your use cases evolve, revisit these choices. Langfuse gives you the data to make these decisions confidently.

---

## Next: Evaluation →

Note: Now that we know how to pick models and parameters, let's learn how to systematically evaluate whether our choices are working.
