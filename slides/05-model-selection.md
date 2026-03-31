# Model Selection

### Module 5: Choosing the Right Model and Parameters

Note: Picking the right model and configuring its parameters correctly is one of the highest-leverage decisions you make. This module covers the Azure OpenAI model landscape, key parameters, and how to use Langfuse to compare model performance.

---

## Azure OpenAI Model Families

| Model | Strengths | Context | Relative Cost |
|---|---|---|---|
| **GPT-4o** | Best all-around quality | 128K | $$$ |
| **GPT-4o-mini** | Fast, cheap, good enough | 128K | $ |
| **o1** | Complex reasoning | 200K | $$$$ |
| **o3** | Advanced reasoning | 200K | $$$$ |
| **o3-mini** | Reasoning, lower cost | 200K | $$ |
| **o4-mini** | Latest reasoning, efficient | 200K | $$ |

Note: This landscape changes fast. The key insight is that there is no single best model. GPT-4o-mini handles 80% of use cases at a fraction of the cost. Reserve the expensive models for tasks that genuinely need them.

--

## Decision Matrix

```
                    Quality
                      ▲
                      │
              o1/o3   │   GPT-4o
           (reasoning)│  (general)
                      │
          ────────────┼──────────── ▶ Cost
                      │
           o3-mini    │  GPT-4o-mini
           o4-mini    │  (everyday)
          (reasoning  │
           on budget) │
                      │
                    Speed
```

Note: Map your use case onto this matrix. Most production workloads should start with GPT-4o-mini and upgrade only when quality is insufficient. Reasoning models are for multi-step logic, math, and code generation where chain-of-thought helps.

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
    model="gpt-4o",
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
    model="gpt-4o",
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
| Classification | 0.0 | 10 | GPT-4o-mini |
| Data extraction | 0.0 | 500 | GPT-4o-mini |
| Q&A (factual) | 0.0-0.3 | 300 | GPT-4o |
| Summarization | 0.3 | 500 | GPT-4o-mini |
| Creative writing | 0.7-0.9 | 2000 | GPT-4o |
| Code generation | 0.0 | 2000 | o3-mini / o4-mini |
| Math / logic | 0.0 | 4000 | o3 / o3-mini |

Note: This table is a starting point, not gospel. The key pattern: low temperature for precision tasks, higher for creative tasks. Cheaper models for simple tasks, reasoning models for complex multi-step logic.

---

## Reasoning Models (o-series)

--

### What Makes Them Different?

- Use internal **chain-of-thought** before answering
- Consume **reasoning tokens** (not visible but billed)
- Better at math, logic, code, and multi-step problems
- **No** temperature or top_p parameters
- Use `reasoning_effort` instead

Note: Reasoning models think before they answer. This thinking uses tokens you pay for but don't see in the output. The trade-off is higher cost and latency for significantly better performance on complex tasks.

--

### reasoning_effort Parameter

```python
response = openai.chat.completions.create(
    model="o3-mini",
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

Note: reasoning_effort replaces temperature for o-series models. Start with medium and only go to high for genuinely hard problems. Low is often sufficient for straightforward reasoning tasks and saves significant cost.

--

### .NET: Reasoning Models

```csharp
var client = new AzureOpenAIClient(
    new Uri(endpoint), new ApiKeyCredential(key));
var chat = client.GetChatClient("o3-mini");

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
1. Prototype with GPT-4o (best quality, fast iteration)
2. Try GPT-4o-mini (80% of quality, 20% of cost)
3. If mini fails → go back to GPT-4o
4. If GPT-4o fails on reasoning → try o3-mini
5. If o3-mini fails → try o3 with high reasoning_effort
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

At 1000 requests/day with GPT-4o-mini:
  Classification: ~$0.03/day
  RAG:            ~$0.67/day

Same with GPT-4o:
  Classification: ~$0.50/day
  RAG:            ~$11/day
```

Note: These are rough estimates but they illustrate why model selection matters at scale. A 15x cost difference between GPT-4o and GPT-4o-mini adds up fast. Use Langfuse cost tracking to get exact numbers for your workload.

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
Model         | Avg Latency | Avg Cost | Avg Score
──────────────|─────────────|──────────|──────────
gpt-4o        | 1.2s        | $0.012   | 0.92
gpt-4o-mini   | 0.4s        | $0.001   | 0.85
o3-mini (med) | 3.1s        | $0.008   | 0.95
```

**Question:** Is the 7% quality improvement worth 12x the cost?

Note: This is the kind of data-driven decision Langfuse enables. Without it, you are guessing. With it, you can make informed trade-offs between quality, cost, and latency. We will build this comparison in the evaluation module.

---

## Key Takeaways

1. **GPT-4o-mini** is the default choice for most tasks
2. **GPT-4o** when mini's quality is insufficient
3. **o-series** for complex reasoning, math, code
4. **Temperature 0** for deterministic tasks
5. Control verbosity via **system prompt**, not just max_completion_tokens
6. **Start cheap**, upgrade based on measured quality
7. Use Langfuse to **compare models** with real data

Note: Model selection is not a one-time decision. As new models launch and your use cases evolve, revisit these choices. Langfuse gives you the data to make these decisions confidently.

---

## Next: Evaluation →

Note: Now that we know how to pick models and parameters, let's learn how to systematically evaluate whether our choices are working.
