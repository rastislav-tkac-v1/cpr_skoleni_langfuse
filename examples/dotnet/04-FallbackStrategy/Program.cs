using System.ClientModel;
using System.Diagnostics;
using Azure.AI.OpenAI;
using LangfuseTraining.Shared;
using LangfuseTraining.FallbackStrategy;
using OpenAI.Chat;

// --- Example 04: Fallback Strategy ---
// Demonstrates a resilient prompt fetching strategy with 3-level fallback:
// Langfuse API -> Local Cache -> Hardcoded Default
// This ensures the app works even when Langfuse is unavailable.

Console.WriteLine("=== 04 - Fallback Strategy ===\n");

using var langfuse = new LangfuseClient();
using var promptService = new PromptCacheService(langfuse);

var client = new AzureOpenAIClient(
    new Uri(Configuration.AzureOpenAiEndpoint),
    new ApiKeyCredential(Configuration.AzureOpenAiApiKey));
var chatClient = client.GetChatClient(Configuration.AzureOpenAiDeploymentName);

const string promptName = "it-support-assistant";

// --- Scenario 1: Normal fetch (should hit Langfuse API or hardcoded default) ---
Console.WriteLine("--- Scenario 1: Normal prompt fetch ---");
using (var activity = LangfuseClient.Source.StartActivity("fallback-scenario-1"))
{
    var (prompt1, source1) = await promptService.GetPromptAsync(promptName);
    Console.WriteLine($"Source: {source1}");
    Console.WriteLine($"Prompt length: {prompt1.Length} chars\n");

    activity?.SetTag("prompt.source", source1);
    activity?.SetTag("prompt.name", promptName);

    // Use the prompt
    var compiled = prompt1.Replace("{{user_question}}", "How do I reset my password?");
    var response = await chatClient.CompleteChatAsync([new UserChatMessage(compiled)]);
    Console.WriteLine($"Response: {response.Value.Content[0].Text}\n");
}

// --- Scenario 2: Fetch again (should be cached now) ---
Console.WriteLine("--- Scenario 2: Cached prompt fetch ---");
// Seed the cache to simulate a previous successful fetch
promptService.SeedCache(promptName,
    "You are an expert IT support agent for AcmeCorp. " +
    "Help with: {{user_question}}. Be thorough and professional.");

using (var activity = LangfuseClient.Source.StartActivity("fallback-scenario-2-cached"))
{
    // Even though we fetch from Langfuse, the cache is also populated
    var (prompt2, source2) = await promptService.GetPromptAsync(promptName);
    Console.WriteLine($"Source: {source2}");
    Console.WriteLine($"Prompt length: {prompt2.Length} chars\n");

    activity?.SetTag("prompt.source", source2);
}

// --- Scenario 3: Simulate Langfuse outage (use a non-existent prompt name) ---
Console.WriteLine("--- Scenario 3: Fallback to hardcoded default ---");
using (var activity = LangfuseClient.Source.StartActivity("fallback-scenario-3-default"))
{
    // Use a prompt name that doesn't exist in Langfuse or cache
    var (prompt3, source3) = await promptService.GetPromptAsync("non-existent-prompt");
    Console.WriteLine($"Source: {source3}");
    Console.WriteLine($"Prompt preview: {prompt3[..Math.Min(80, prompt3.Length)]}...\n");

    activity?.SetTag("prompt.source", source3);

    var response = await chatClient.CompleteChatAsync(
        [new UserChatMessage(prompt3.Replace("{{user_question}}", "My monitor is flickering"))]);
    Console.WriteLine($"Response: {response.Value.Content[0].Text}\n");
}

langfuse.Flush();
Console.WriteLine("All fallback scenarios traced to Langfuse.");
