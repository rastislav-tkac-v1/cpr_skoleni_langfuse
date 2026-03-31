using Microsoft.Extensions.Caching.Memory;
using LangfuseTraining.Shared;

namespace LangfuseTraining.FallbackStrategy;

/// <summary>
/// Fetches prompts with a 3-level fallback chain:
/// 1. Langfuse API (with retry)
/// 2. Local in-memory cache (populated on successful fetches)
/// 3. Hardcoded default prompt
///
/// This pattern ensures the application stays functional even if Langfuse is unavailable.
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
    /// Fetches a prompt with the full fallback chain.
    /// Returns a tuple of (promptContent, sourceLevel) where sourceLevel indicates which fallback was used.
    /// </summary>
    public async Task<(string Prompt, string Source)> GetPromptAsync(string name, int maxRetries = 2)
    {
        // Level 1: Try Langfuse API with simple retry logic
        for (int attempt = 0; attempt <= maxRetries; attempt++)
        {
            try
            {
                var prompt = await _langfuse.GetPromptAsync(name);
                if (prompt != null)
                {
                    // Cache the successful result for fallback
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
                    // Simple exponential backoff: 500ms, 1000ms
                    var delay = TimeSpan.FromMilliseconds(500 * Math.Pow(2, attempt));
                    Console.WriteLine($"  Retrying in {delay.TotalMilliseconds}ms...");
                    await Task.Delay(delay);
                }
            }
        }

        // Level 2: Try local cache
        if (_cache.TryGetValue($"prompt:{name}", out string? cachedPrompt) && cachedPrompt != null)
        {
            Console.WriteLine($"  Using cached prompt for '{name}'");
            return (cachedPrompt, "local-cache");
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
    /// Pre-populates the cache with a prompt (useful for seeding known prompts).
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
