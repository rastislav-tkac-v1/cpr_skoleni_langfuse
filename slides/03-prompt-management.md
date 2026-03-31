# Prompt Management

### Module 3: Version, Deploy, and Track Prompts

Note: Prompt management is one of the most practical features of Langfuse. It decouples prompt iteration from code deployments, letting your team move faster and safer.

---

## Why Externalize Prompts?

| Hardcoded Prompts | Managed Prompts |
|---|---|
| Change = redeploy | Change = UI update |
| No version history | Full version history |
| No A/B testing | Label-based rollout |
| Scattered across codebase | Single source of truth |
| No audit trail | Who changed what, when |

Note: When prompts live in your code, every tweak requires a PR, review, build, and deploy. With Langfuse prompt management, anyone with access can iterate on prompts and roll them out instantly. You still get version control and can roll back.

--

## The Prompt Iteration Loop

```
 ┌────────────────┐
 │ Edit prompt    │
 │ in Langfuse UI │
 ├────────────────┤
 │ Label as       │──────────▶ App fetches
 │ "production"   │           latest prompt
 ├────────────────┤
 │ Monitor traces │◀────────── Traces link back
 │ & scores       │           to prompt version
 └────────────────┘
```

Note: This is the core workflow. Edit in the UI, label it, your app picks it up. Traces automatically link to the prompt version used, so you can see how each version performs.

---

## Prompt Data Model

```
Prompt
 ├── name: "qa-system-prompt"    (unique identifier)
 ├── type: "text" | "chat"
 ├── versions:
 │    ├── v1: "Answer the question: {{question}}"
 │    ├── v2: "Answer concisely: {{question}}"
 │    └── v3: "You are a helpful assistant..."
 ├── labels:
 │    ├── "production" → v2
 │    ├── "staging" → v3
 │    └── "latest" → v3
 └── config: { model: "gpt-4o", temperature: 0.2 }
```

Note: Each prompt has a name, type, multiple versions, and labels that point to specific versions. The config field lets you store model parameters alongside the prompt, keeping everything together.

--

## Prompt Types

**Text prompt** -- a single string with `{{variables}}`

```
You are a helpful assistant for {{company}}.
Answer the user's question about {{topic}} concisely.
```

**Chat prompt** -- an array of messages

```json
[
  {"role": "system", "content": "You help with {{topic}}."},
  {"role": "user", "content": "{{question}}"}
]
```

Note: Text prompts are simpler and work as system prompts or single-turn templates. Chat prompts give you the full message array structure, which is useful when you want to control the exact conversation format.

---

## Creating Prompts in the UI

### Steps:

1. Go to **Prompts** in the left sidebar
2. Click **+ New Prompt**
3. Choose a **name** (e.g., `qa-system-prompt`)
4. Select **type**: Text or Chat
5. Write your prompt with `{{variables}}`
6. Optionally set **config** (model, temperature)
7. Click **Save** -- creates version 1

Note: Let's do this together now. Create a prompt called "qa-system-prompt" with a variable for the user's question. We will fetch this prompt in code in the next slides.

--

## Labels and Versions

- Each **Save** creates a new version (immutable)
- Assign **labels** to point to specific versions
- Built-in labels: `production`, `staging`, `latest`
- Custom labels: `experiment-a`, `canary`, etc.

```
v1 ──────────────────────
v2 ──── "production" ────   ← your app uses this
v3 ──── "staging" ────────  ← testing this
```

Note: Labels are pointers, not copies. Moving the "production" label from v2 to v3 is instant and atomic. Your app always fetches by label, so it picks up the new version on the next request.

---

## Fetching Prompts in Code

<div class="columns">
<div class="column">

**Python**
```python
from langfuse import Langfuse

lf = Langfuse()

# Fetch production version
prompt = lf.get_prompt(
    name="qa-system-prompt",
    label="production",
    cache_ttl_seconds=300,
)
```

</div>
<div class="column">

**.NET (REST API)**
```csharp
var url = $"{host}/api/public/v2/prompts"
    + $"/{promptName}"
    + $"?label=production";

var request = new HttpRequestMessage(
    HttpMethod.Get, url);
request.Headers.Authorization =
    new AuthenticationHeaderValue(
        "Basic", authToken);

var resp = await http.SendAsync(request);
var json = await resp.Content
    .ReadAsStringAsync();
```

</div>
</div>

Note: The Python SDK has a dedicated get_prompt method with built-in caching. For .NET, you call the REST API. We will add caching and fallback logic in the next module. The label parameter is optional; it defaults to "production".

---

## Compiling Prompts with Variables

<div class="columns">
<div class="column">

**Python**
```python
prompt = lf.get_prompt("qa-system-prompt")

# Compile: replace {{variables}}
compiled = prompt.compile(
    question="What is Langfuse?",
    company="Acme Corp",
)
# Returns the final string or messages

response = openai.chat.completions.create(
    model=prompt.config["model"],
    messages=[
        {"role": "system", "content": compiled}
    ],
)
```

</div>
<div class="column">

**.NET**
```csharp
// After fetching JSON from REST API:
var template = promptData.Prompt;
// "You are a helper for {{company}}..."

var compiled = template
    .Replace("{{company}}", "Acme Corp")
    .Replace("{{question}}", question);

var messages = new List<ChatMessage> {
    new SystemChatMessage(compiled)
};

var response = await chat
    .CompleteChatAsync(messages);
```

</div>
</div>

Note: The Python SDK has a compile method that handles variable substitution. In .NET, you do a simple string Replace since the REST API returns the raw template. For chat-type prompts in Python, compile returns the full messages array.

---

## Linking Generations to Prompts

This is critical for tracking which prompt version produced which output.

<div class="columns">
<div class="column">

**Python**
```python
@observe()
def answer(question: str):
    prompt = lf.get_prompt("qa-system-prompt")
    compiled = prompt.compile(
        question=question
    )

    # link this span to the prompt version
    get_client().update_current_span(
        metadata={"prompt_version": prompt.version},
    )

    return openai.chat.completions.create(
        model="gpt-4o",
        messages=[{"role": "system",
                   "content": compiled}],
    ).choices[0].message.content
```

</div>
<div class="column">

**.NET**
```csharp
using (var activity = source
    .StartActivity("generation"))
{
    // Link to prompt via OTEL tags
    activity?.SetTag(
        "langfuse.prompt.name",
        "qa-system-prompt");
    activity?.SetTag(
        "langfuse.prompt.version",
        promptVersion);
}

var response = await chat
    .CompleteChatAsync(messages);
```

</div>
</div>

Note: In Python, use get_client().update_current_span() to attach the prompt version as metadata. In .NET, set the langfuse.prompt.name and langfuse.prompt.version OTEL tags. This link lets you filter traces by prompt version and compare performance.

---

## Prompt + Config Pattern

Store model parameters alongside the prompt:

```json
{
  "name": "qa-system-prompt",
  "prompt": "You are a helpful assistant...",
  "config": {
    "model": "gpt-4o",
    "temperature": 0.2,
    "max_completion_tokens": 500
  }
}
```

<div class="columns">
<div class="column">

**Python**
```python
prompt = lf.get_prompt("qa-system-prompt")
model = prompt.config["model"]
temp = prompt.config["temperature"]
```

</div>
<div class="column">

**.NET**
```csharp
var config = promptData.Config;
var model = config["model"];
var temp = config["temperature"];
```

</div>
</div>

Note: Storing model config with the prompt means you can change both the prompt text and the model parameters without a code change. This is especially useful for A/B testing different models or temperatures.

---

## Workflow: Prompt Lifecycle

1. **Develop** -- create prompt in UI, test with playground
2. **Stage** -- label as `staging`, verify in staging environment
3. **Deploy** -- move `production` label to new version
4. **Monitor** -- check traces linked to the new version
5. **Rollback** -- move `production` label back if quality drops

Note: This workflow mirrors software deployment but for prompts. The key insight is that labels are cheap pointers. Moving a label takes milliseconds and your app picks up the change on the next request (or after the cache TTL expires).

---

## Key Takeaways

1. **Externalize prompts** to decouple iteration from deploys
2. Use **labels** (`production`, `staging`) for safe rollouts
3. **Compile** prompts with variables at runtime
4. **Link generations** to prompt versions for traceability
5. Store **model config** alongside prompts
6. Python: `get_prompt()` with built-in caching
7. .NET: REST API + manual caching (next module)

Note: Prompt management becomes essential once you have more than one person working on your LLM application. It is the single most impactful feature for team productivity.

---

## Next: Fallback Strategy →

Note: What happens when Langfuse is down and your app cannot fetch prompts? That is exactly what we cover next.
