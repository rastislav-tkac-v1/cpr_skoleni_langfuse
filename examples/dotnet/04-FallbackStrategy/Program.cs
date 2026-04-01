using System.ClientModel;
using System.Diagnostics;
using Azure.AI.OpenAI;
using LangfuseTraining.Shared;
using LangfuseTraining.FallbackStrategy;
using OpenAI.Chat;

// --- Example 04: Fallback Strategy ---
// Demonstrates a cache-first prompt fetching strategy with 3-level fallback:
// 1. Local Cache (fastest) -> 2. Langfuse API -> 3. Hardcoded Default
// This ensures the app works even when Langfuse is unavailable.

Console.WriteLine("=== 04 - Fallback Strategy ===\n");

using var langfuse = new LangfuseClient();
using var promptService = new PromptCacheService(langfuse);

var client = new AzureOpenAIClient(
    new Uri(Configuration.AzureOpenAiEndpoint),
    new ApiKeyCredential(Configuration.AzureOpenAiApiKey));
var chatClient = client.GetChatClient(Configuration.AzureOpenAiDeploymentName);

const string promptName = "it-support-assistant";

// --- Scenario 1: First call (cache empty -> hits Langfuse API or hardcoded default) ---
Console.WriteLine("--- Scenario 1: First call (cache is empty) ---");
using (var activity = LangfuseClient.Source.StartActivity("fallback-scenario-1-cold"))
{
    var (prompt, source) = await promptService.GetPromptAsync(promptName);
    Console.WriteLine($"  Source: {source}");
    Console.WriteLine($"  Prompt length: {prompt.Length} chars");

    activity?.SetTag("prompt.source", source);
    activity?.SetTag("prompt.name", promptName);

    // Use the prompt to make an LLM call
    var compiled = prompt.Replace("{{user_question}}", "How do I reset my password?");
    var response = await chatClient.CompleteChatAsync([new UserChatMessage(compiled)]);
    Console.WriteLine($"  Response: {response.Value.Content[0].Text[..Math.Min(100, response.Value.Content[0].Text.Length)]}...\n");
}

// --- Scenario 2: Second call (cache is warm -> instant, no network call) ---
Console.WriteLine("--- Scenario 2: Second call (served from cache) ---");
using (var activity = LangfuseClient.Source.StartActivity("fallback-scenario-2-cached"))
{
    var (prompt, source) = await promptService.GetPromptAsync(promptName);
    Console.WriteLine($"  Source: {source}  <-- no Langfuse API call needed");
    Console.WriteLine($"  Prompt length: {prompt.Length} chars\n");

    activity?.SetTag("prompt.source", source);
}

// --- Scenario 3: Force refresh (explicitly update cache from Langfuse) ---
Console.WriteLine("--- Scenario 3: Explicit refresh ---");
using (var activity = LangfuseClient.Source.StartActivity("fallback-scenario-3-refresh"))
{
    var (prompt, source) = await promptService.RefreshPromptAsync(promptName);
    Console.WriteLine($"  Source: {source}");
    Console.WriteLine($"  Cache updated with latest version from Langfuse\n");

    activity?.SetTag("prompt.source", source);
}

// --- Scenario 4: Unknown prompt (falls through to hardcoded default) ---
Console.WriteLine("--- Scenario 4: Unknown prompt (hardcoded default) ---");
using (var activity = LangfuseClient.Source.StartActivity("fallback-scenario-4-default"))
{
    var (prompt, source) = await promptService.GetPromptAsync("unknown-prompt-name");
    Console.WriteLine($"  Source: {source}");
    Console.WriteLine($"  Prompt preview: {prompt[..Math.Min(60, prompt.Length)]}...\n");

    activity?.SetTag("prompt.source", source);
}

langfuse.Flush();
Console.WriteLine("All fallback scenarios traced to Langfuse.");
Console.WriteLine("\nKey takeaway: cache-first means most calls are instant.");
Console.WriteLine("Langfuse outages don't affect your app as long as the cache is warm.");
