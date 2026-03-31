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

## .NET: Building Robust Fallback

Three layers of defense:

```
1. IMemoryCache     → fast, in-process
2. Polly retry      → transient failure recovery
3. Hardcoded default → last resort
```

Note: .NET does not have built-in prompt caching, so we build it ourselves using standard .NET patterns. IMemoryCache for the hot path, Polly for retry and circuit breaking, and a hardcoded default as the ultimate fallback.

--

### Layer 1: IMemoryCache

```csharp
public class PromptService
{
    private readonly IMemoryCache _cache;
    private readonly HttpClient _http;

    public async Task<string> GetPromptAsync(
        string name)
    {
        if (_cache.TryGetValue(name, out string cached))
            return cached;

        var prompt = await FetchFromLangfuse(name);

        _cache.Set(name, prompt, new MemoryCacheEntryOptions
        {
            AbsoluteExpirationRelativeToNow =
                TimeSpan.FromMinutes(5),
        });

        return prompt;
    }
}
```

Note: IMemoryCache is built into ASP.NET Core. We cache the prompt for 5 minutes, matching the Python SDK's cache_ttl_seconds pattern. This eliminates most API calls and provides resilience during short outages.

--

### Layer 2: Polly Circuit Breaker

```csharp
var retryPolicy = Policy
    .Handle<HttpRequestException>()
    .WaitAndRetryAsync(2,
        attempt => TimeSpan.FromSeconds(attempt));

var circuitBreaker = Policy
    .Handle<HttpRequestException>()
    .CircuitBreakerAsync(
        exceptionsAllowedBeforeBraking: 3,
        durationOfBreak: TimeSpan.FromMinutes(1));

var policyWrap = Policy.WrapAsync(
    retryPolicy, circuitBreaker);

var prompt = await policyWrap.ExecuteAsync(
    () => FetchFromLangfuse(name));
```

Note: Polly adds retry logic with exponential backoff and a circuit breaker. After 3 consecutive failures, the circuit opens for 1 minute, preventing thundering herd requests to a down Langfuse instance. This protects both your app and Langfuse during recovery.

--

### Layer 3: Hardcoded Default

```csharp
public async Task<string> GetPromptWithFallbackAsync(
    string name)
{
    try
    {
        // Try cache first, then API with Polly
        return await GetPromptAsync(name);
    }
    catch (Exception ex)
    {
        _logger.LogWarning(ex,
            "Langfuse prompt fetch failed, using default");

        return name switch
        {
            "qa-system-prompt" =>
                "You are a helpful assistant. "
                + "Answer: {{question}}",
            "summary-prompt" =>
                "Summarize: {{text}}",
            _ => throw new InvalidOperationException(
                $"No fallback for prompt: {name}")
        };
    }
}
```

Note: The hardcoded default is your last line of defense. Keep these defaults in a single, well-known location in your codebase. They should be functional but do not need to be perfect. Log a warning so you know it is happening.

---

## Architecture: Fallback Decision Tree

```
            ┌─────────────┐
            │ Get Prompt   │
            └──────┬──────┘
                   │
           ┌───────▼───────┐
           │ In-memory cache│──── hit ──▶ Use cached ✓
           └───────┬───────┘
                   │ miss
           ┌───────▼───────┐
           │ Call Langfuse  │──── ok ──▶ Cache & use ✓
           │ API (+ Polly)  │
           └───────┬───────┘
                   │ fail
           ┌───────▼───────┐
           │ Stale cache?   │──── yes ─▶ Use stale ✓
           └───────┬───────┘
                   │ no
           ┌───────▼───────┐
           │ Hardcoded      │──────────▶ Use default ✓
           │ default        │
           └───────────────┘
```

Note: This is the complete decision tree. Notice the "stale cache" layer -- even after the cache TTL expires, you can choose to serve stale data rather than failing. This is a common pattern called stale-while-revalidate.

--

### Stale-While-Revalidate Pattern

```csharp
// Keep a separate "last known good" value
private readonly ConcurrentDictionary<string, string>
    _lastKnown = new();

public async Task<string> GetPromptAsync(string name)
{
    try
    {
        var prompt = await FetchWithCacheAsync(name);
        _lastKnown[name] = prompt;  // always update
        return prompt;
    }
    catch
    {
        if (_lastKnown.TryGetValue(name, out var stale))
            return stale;  // stale but functional
        return GetHardcodedDefault(name);
    }
}
```

Note: The ConcurrentDictionary acts as an unbounded backup cache. Every successful fetch updates it. If the primary cache and API both fail, you fall back to the last known good value. This means after one successful fetch, you never hit the hardcoded default.

---

## Best Practices for Production Resilience

--

### Do

- Set `cache_ttl_seconds` in Python (300s is a good default)
- Always provide a `fallback` parameter in Python
- Use `IMemoryCache` + Polly in .NET
- Keep hardcoded defaults for critical prompts
- Log warnings on fallback usage
- Monitor fallback rate as a metric

### Don't

- Fetch prompts on every request without caching
- Let prompt fetch failures crash your app
- Use infinite cache TTL (you will miss updates)
- Ignore the circuit breaker pattern for .NET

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
// .NET: warm cache in Program.cs
var promptService = app.Services
    .GetRequiredService<PromptService>();
await promptService.WarmCacheAsync(
    ["qa-system-prompt", "summary-prompt"]);
```

Note: Cache warming at startup ensures your first real requests are fast and that you have cached values even if Langfuse goes down immediately after your app starts. This is especially important for containerized apps that restart frequently.

---

## Key Takeaways

1. **Tracing** is fire-and-forget -- no fallback needed
2. **Prompt management** is in the critical path -- fallback is mandatory
3. Python: use `cache_ttl_seconds` + `fallback` parameter
4. .NET: `IMemoryCache` + Polly + hardcoded defaults
5. Implement **stale-while-revalidate** for maximum resilience
6. **Warm caches** at startup
7. **Monitor** fallback usage in your metrics

Note: This pattern applies to any external dependency, not just Langfuse. The same cache-retry-fallback approach works for feature flags, config services, etc.

---

## Next: Model Selection →

Note: Now that we have resilient prompt management, let's talk about choosing the right model and parameters for your use case.
