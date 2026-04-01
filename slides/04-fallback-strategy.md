# Fallback Strategy

### Module 4: Resilience When Langfuse is Unavailable

Note: Your LLM application must never go down just because your observability platform is unavailable. This module covers how to make both tracing and prompt management resilient.

---

## What Happens When Langfuse is Down?

Two distinct concerns:

| Feature | Risk Level | Why |
|---|---|---|
| **Tracing** | Low | Fire-and-forget, async |
| **Prompt Management** | High | Synchronous fetch, blocks your app |

Note: Tracing is designed to be non-blocking. Both the Python SDK and the OTEL exporter send data asynchronously. If Langfuse is down, traces are silently dropped and your app keeps running. Prompt management is the opposite -- if your app fetches a prompt on every request and Langfuse is down, your app fails.

---

## Tracing: Safe by Default

--

### Python SDK

```python
from langfuse.openai import openai

# If Langfuse is unreachable:
# - LLM calls still work normally
# - Trace data is buffered and retried
# - After buffer is full, data is dropped
# - No exceptions thrown to your code

response = openai.chat.completions.create(
    model="gpt-4o",
    messages=[{"role": "user", "content": "Hi"}],
)
# This always works, even if Langfuse is down
```

Note: The Python SDK uses a background thread to flush traces. It has an internal buffer and retry logic. If Langfuse is completely unreachable, the buffer eventually fills up and data is silently discarded. Your application code never sees an exception from tracing.

--

### .NET OTEL Exporter

```csharp
// The OTEL exporter is also fire-and-forget
var tracerProvider = Sdk.CreateTracerProviderBuilder()
    .AddSource("Azure.AI.OpenAI.*")
    .AddLangfuseExporter()  // non-blocking
    .Build();

// If Langfuse is down:
// - OTEL batches traces in memory
// - Retries with exponential backoff
// - Eventually drops after timeout
// - Azure.AI.OpenAI calls are unaffected
```

Note: OpenTelemetry exporters are designed to be resilient. The batch processor holds spans in memory and retries. This is a core OTEL design principle -- instrumentation must never break the application.

---

## Prompt Management: Needs Explicit Fallback

```
App starts → Fetch prompt → Langfuse down → ???
                                              │
                        ┌─────────────────────┤
                        │                     │
                   No fallback:          With fallback:
                   App crashes 💥        Use cached/default ✓
```

Note: Unlike tracing, prompt fetching is in the critical path. If you do not handle this, your app will throw an exception and fail. Let's look at how to build proper fallback in both Python and .NET.

---

## Python: Built-in Cache + Fallback

```python
from langfuse import Langfuse

lf = Langfuse()

# Option 1: Cache with TTL
prompt = lf.get_prompt(
    name="qa-system-prompt",
    label="production",
    cache_ttl_seconds=300,  # 5 min cache
)

# Option 2: Fallback parameter (v2.52+)
prompt = lf.get_prompt(
    name="qa-system-prompt",
    label="production",
    cache_ttl_seconds=300,
    fallback="You are a helpful assistant. "
             "Answer: {{question}}",
)
```

Note: cache_ttl_seconds keeps the prompt in memory for the specified duration. During that window, no API call is made. The fallback parameter provides a hardcoded default that is used if both the API call and cache miss fail. Use both together for maximum resilience.

--

## Python: Cache Behavior

```
Request 1 → API call → cache prompt (TTL=300s) → use prompt
Request 2 → cache hit (< 300s)                 → use prompt
Request 3 → cache expired → API call           → use prompt
Request 4 → cache expired → API fails!
         → fallback string used                 → use fallback
```

Note: The cache is an in-memory LRU cache. When the TTL expires, the SDK tries to refresh from the API. If the API call fails and there is a fallback, it uses the fallback. If there is no fallback, it throws an exception. Always set a fallback for production apps.

---

## .NET: Cache-First Fallback (PromptCacheService)

Three layers of defense:

```
1. IMemoryCache      → fastest, no network call
2. Langfuse API      → on cache miss, with retry
3. Hardcoded default → last resort
```

Note: .NET does not have built-in prompt caching like the Python SDK, so we build it ourselves. The key insight: check cache first, only call Langfuse on miss or expiry.

--

### Layer 1: Cache First

```csharp
public class PromptCacheService
{
    private readonly IMemoryCache _cache;
    private readonly LangfuseClient _langfuse;

    public async Task<(string Prompt, string Source)>
        GetPromptAsync(string name)
    {
        // Cache hit → instant, no network call
        if (_cache.TryGetValue($"prompt:{name}",
            out string? cached) && cached != null)
        {
            return (cached, "local-cache");
        }

        // Cache miss → fetch from Langfuse
        // (see next slide)
    }
}
```

Note: IMemoryCache is built into .NET. We check it first on every call. After the initial fetch from Langfuse populates the cache, all subsequent calls within the TTL window are served instantly with zero latency.

--

### Layer 2: Langfuse API with Retry

```csharp
// Cache miss → fetch from Langfuse with simple retry
for (int attempt = 0; attempt <= maxRetries; attempt++)
{
    try
    {
        var prompt = await _langfuse.GetPromptAsync(name);
        if (prompt != null)
        {
            // Populate cache for next time
            _cache.Set($"prompt:{name}", prompt,
                _cacheOptions);
            return (prompt, "langfuse-api");
        }
        break; // 404 — no point retrying
    }
    catch (Exception)
    {
        // Exponential backoff: 500ms, 1s
        await Task.Delay(
            TimeSpan.FromMilliseconds(500 * Math.Pow(2, attempt)));
    }
}
```

Note: Simple retry with exponential backoff. No external dependency like Polly needed for this pattern. On success, the result is cached so the next call is instant. For production apps with heavier requirements, consider adding Polly for circuit breaker support.

--

### Layer 3: Hardcoded Default

```csharp
// All retries failed, no cache → last resort
if (DefaultPrompts.TryGetValue(name, out var defaultPrompt))
{
    return (defaultPrompt, "hardcoded-default");
}

return ("You are a helpful assistant.",
    "hardcoded-generic");
```

```csharp
// Defaults live in one place in your codebase
private static readonly Dictionary<string, string>
    DefaultPrompts = new()
{
    ["it-support-assistant"] =
        "You are an IT support assistant. "
        + "User question: {{user_question}}",
};
```

Note: Hardcoded defaults are your last line of defense. They should be functional but do not need to be perfect. Keep them in a single, well-known location. Log a warning so you know fallback is happening.

---

## Architecture: Fallback Decision Tree

```
            ┌─────────────┐
            │ Get Prompt  │
            └──────┬──────┘
                   │
           ┌───────▼────────┐
           │ In-memory cache│──── hit ──▶ Use cached ✓
           └───────┬────────┘
                   │ miss
           ┌───────▼────────┐
           │ Call Langfuse  │──── ok ──▶ Cache & use ✓
           │ API (+ Polly)  │
           └───────┬────────┘
                   │ fail
           ┌───────▼────────┐
           │ Stale cache?   │──── yes ─▶ Use stale ✓
           └───────┬────────┘
                   │ no
           ┌───────▼────────┐
           │ Hardcoded      │──────────▶ Use default ✓
           │ default        │
           └────────────────┘
```

Note: This is the complete decision tree. Notice the "stale cache" layer -- even after the cache TTL expires, you can choose to serve stale data rather than failing. This is a common pattern called stale-while-revalidate.

--

### Explicit Refresh

```csharp
// Force-refresh a prompt (e.g., on a timer or webhook)
public async Task<(string Prompt, string Source)>
    RefreshPromptAsync(string name)
{
    try
    {
        var prompt = await _langfuse.GetPromptAsync(name);
        if (prompt != null)
        {
            _cache.Set($"prompt:{name}", prompt,
                _cacheOptions);
            return (prompt, "langfuse-api");
        }
    }
    catch { /* fall through */ }

    // Refresh failed → serve from cache or default
    return await GetPromptAsync(name, maxRetries: 0);
}
```

Note: Use RefreshPromptAsync on a background timer or triggered by a webhook from Langfuse. This keeps your cache warm without relying on TTL expiry. If the refresh fails, the existing cached value continues to be served — your app is never affected.

---

## Best Practices for Production Resilience

--

### Do

- Set `cache_ttl_seconds` in Python (300s is a good default)
- Always provide a `fallback` parameter in Python
- Use `IMemoryCache` with cache-first pattern in .NET
- Keep hardcoded defaults for critical prompts
- Log warnings on fallback usage
- Monitor fallback rate as a metric

### Don't

- Fetch prompts on every request without caching
- Let prompt fetch failures crash your app
- Use infinite cache TTL (you will miss updates)
- Skip caching entirely (every call = network call)

Note: The goal is that your users never notice Langfuse being down. Tracing data loss is acceptable; application failures are not.

--

### Startup Warming

```python
# Python: warm the cache at startup
lf = Langfuse()
critical_prompts = [
    "qa-system-prompt",
    "summary-prompt",
    "classifier-prompt",
]
for name in critical_prompts:
    lf.get_prompt(name, cache_ttl_seconds=300)
```

```csharp
// .NET: warm cache at startup using SeedCache or RefreshPromptAsync
var promptService = new PromptCacheService(langfuse);

foreach (var name in new[] { "qa-system-prompt", "summary-prompt" })
{
    await promptService.RefreshPromptAsync(name);
}
// Cache is now warm — first real request is instant
```

Note: Cache warming at startup ensures your first real requests are fast and that you have cached values even if Langfuse goes down immediately after your app starts. This is especially important for containerized apps that restart frequently.

---

## Key Takeaways

1. **Tracing** is fire-and-forget -- no fallback needed
2. **Prompt management** is in the critical path -- fallback is mandatory
3. Python: use `cache_ttl_seconds` + `fallback` parameter
4. .NET: **cache-first** with `IMemoryCache` + retry + hardcoded defaults
5. Use **explicit refresh** (timer/webhook) to keep cache warm
6. **Warm caches** at startup
7. **Monitor** fallback usage in your metrics

Note: This pattern applies to any external dependency, not just Langfuse. The same cache-retry-fallback approach works for feature flags, config services, etc.

---

## Next: Model Selection →

Note: Now that we have resilient prompt management, let's talk about choosing the right model and parameters for your use case.
