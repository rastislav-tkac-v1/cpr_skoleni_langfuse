using Microsoft.Extensions.Caching.Memory;
using LangfuseTraining.Shared;

namespace LangfuseTraining.FallbackStrategy;

/// <summary>
/// Fetches prompts with a cache-first fallback chain:
/// 1. Local in-memory cache (fastest, no network call)
/// 2. Langfuse API (with retry, refreshes cache on success)
/// 3. Hardcoded default prompt (last resort)
///
/// This pattern minimizes latency (cache hit = no network call) while
/// keeping prompts fresh via TTL-based expiry and background refresh.
/// </summary>
public class PromptCacheService : IDisposable
{
    private readonly LangfuseClient _langfuse;
    private readonly IMemoryCache _cache;
    private readonly MemoryCacheEntryOptions _cacheOptions;

    // Hardcoded defaults as the last resort fallback
    private static readonly Dictionary<string, string> DefaultPrompts = new()
    {
        ["it-support-assistant"] =
            """
            You are an IT support assistant. Help the user with their technical issue.
            Be concise and provide step-by-step instructions when applicable.

            User question: {{user_question}}

            Provide a helpful response:
            """,
        ["classification-prompt"] =
            """
            Classify the following message into one category: hardware, software, network, general.
            Message: {{message}}
            Category:
            """
    };

    public PromptCacheService(LangfuseClient langfuse)
    {
        _langfuse = langfuse;
        _cache = new MemoryCache(new MemoryCacheOptions());
        _cacheOptions = new MemoryCacheEntryOptions()
            .SetSlidingExpiration(TimeSpan.FromMinutes(30))
            .SetAbsoluteExpiration(TimeSpan.FromHours(2));
    }

    /// <summary>
    /// Fetches a prompt with the cache-first fallback chain.
    /// Returns a tuple of (promptContent, sourceLevel).
    /// </summary>
    public async Task<(string Prompt, string Source)> GetPromptAsync(string name, int maxRetries = 2)
    {
        // Level 1: Check local cache first (zero latency)
        if (_cache.TryGetValue($"prompt:{name}", out string? cachedPrompt) && cachedPrompt != null)
        {
            return (cachedPrompt, "local-cache");
        }

        // Level 2: Cache miss — fetch from Langfuse API with retry
        for (int attempt = 0; attempt <= maxRetries; attempt++)
        {
            try
            {
                var prompt = await _langfuse.GetPromptAsync(name);
                if (prompt != null)
                {
                    // Populate cache for subsequent calls
                    _cache.Set($"prompt:{name}", prompt, _cacheOptions);
                    return (prompt, "langfuse-api");
                }
                break; // 404 - no point retrying
            }
            catch (Exception ex)
            {
                Console.WriteLine($"  Attempt {attempt + 1}/{maxRetries + 1} failed: {ex.Message}");
                if (attempt < maxRetries)
                {
                    var delay = TimeSpan.FromMilliseconds(500 * Math.Pow(2, attempt));
                    Console.WriteLine($"  Retrying in {delay.TotalMilliseconds}ms...");
                    await Task.Delay(delay);
                }
            }
        }

        // Level 3: Hardcoded default
        if (DefaultPrompts.TryGetValue(name, out var defaultPrompt))
        {
            Console.WriteLine($"  Using hardcoded default prompt for '{name}'");
            return (defaultPrompt, "hardcoded-default");
        }

        return ("You are a helpful assistant. Answer the user's question.", "hardcoded-generic");
    }

    /// <summary>
    /// Forces a refresh from Langfuse, updating the cache.
    /// Falls back to existing cache/default if Langfuse is unreachable.
    /// </summary>
    public async Task<(string Prompt, string Source)> RefreshPromptAsync(string name)
    {
        try
        {
            var prompt = await _langfuse.GetPromptAsync(name);
            if (prompt != null)
            {
                _cache.Set($"prompt:{name}", prompt, _cacheOptions);
                return (prompt, "langfuse-api");
            }
        }
        catch (Exception ex)
        {
            Console.WriteLine($"  Refresh failed: {ex.Message}");
        }

        // Fall back to whatever we have
        return await GetPromptAsync(name, maxRetries: 0);
    }

    /// <summary>
    /// Pre-populates the cache with a prompt (useful for warm-up on startup).
    /// </summary>
    public void SeedCache(string name, string promptContent)
    {
        _cache.Set($"prompt:{name}", promptContent, _cacheOptions);
    }

    public void Dispose()
    {
        _cache.Dispose();
    }
}
