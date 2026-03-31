using System.ClientModel;
using System.Diagnostics;
using Azure.AI.OpenAI;
using LangfuseTraining.Shared;
using OpenAI.Chat;

namespace LangfuseTraining.RagApp;

/// <summary>
/// RAG pipeline that orchestrates: retrieve -> build augmented prompt -> generate answer.
/// Each step is traced as a child span in Langfuse for full observability.
/// </summary>
public class RagPipeline
{
    private readonly InMemoryVectorStore _vectorStore;
    private readonly ChatClient _chatClient;
    private readonly string _modelName;

    public RagPipeline(InMemoryVectorStore vectorStore, AzureOpenAIClient openAiClient, string deploymentName)
    {
        _vectorStore = vectorStore;
        _chatClient = openAiClient.GetChatClient(deploymentName);
        _modelName = deploymentName;
    }

    /// <summary>
    /// Runs the full RAG pipeline for a user question.
    /// Creates a parent trace with child spans for each step.
    /// </summary>
    public async Task<string> AnswerAsync(string question)
    {
        using var rootActivity = LangfuseClient.Source.StartActivity("rag-pipeline");
        if (rootActivity == null) return await SimpleAnswer(question);

        LangfuseClient.SetLangfuseAttributes(rootActivity,
            metadata: new Dictionary<string, object>
            {
                ["pipeline"] = "rag",
                ["question"] = question
            });

        rootActivity.SetTag("rag.question", question);

        // --- Step 1: Retrieve relevant documents ---
        var results = await RetrieveAsync(question, rootActivity);

        // --- Step 2: Build augmented prompt ---
        var augmentedPrompt = BuildAugmentedPrompt(question, results, rootActivity);

        // --- Step 3: Generate answer ---
        var answer = await GenerateAsync(augmentedPrompt, results, rootActivity);

        return answer;
    }

    private async Task<List<(Document Document, double Score)>> RetrieveAsync(
        string question, Activity parentActivity)
    {
        using var activity = LangfuseClient.Source.StartActivity(
            "retrieve-documents", ActivityKind.Internal, parentActivity.Context);

        var results = await _vectorStore.SearchAsync(question, topK: 3);

        if (activity != null)
        {
            // Log retrieved document IDs and scores as span metadata
            var docIds = string.Join(", ", results.Select(r => r.Document.Id));
            var scores = string.Join(", ", results.Select(r => r.Score.ToString("F4")));

            activity.SetTag("rag.retrieved_doc_ids", docIds);
            activity.SetTag("rag.similarity_scores", scores);
            activity.SetTag("rag.num_results", results.Count);

            Console.WriteLine($"  Retrieved {results.Count} documents:");
            foreach (var (doc, score) in results)
            {
                Console.WriteLine($"    - [{doc.Id}] {doc.Title} (score: {score:F4})");
            }
        }

        return results;
    }

    private string BuildAugmentedPrompt(
        string question,
        List<(Document Document, double Score)> results,
        Activity parentActivity)
    {
        using var activity = LangfuseClient.Source.StartActivity(
            "build-augmented-prompt", ActivityKind.Internal, parentActivity.Context);

        // Build context from retrieved documents
        var contextParts = results.Select((r, i) =>
            $"[Source {i + 1}: {r.Document.Title} ({r.Document.Category})]:\n{r.Document.Content}");
        var context = string.Join("\n\n", contextParts);

        var augmentedPrompt =
            $"""
            You are an IT support assistant. Answer the user's question based ONLY on the provided context.
            If the context doesn't contain enough information, say so clearly.
            Always cite which source(s) you used in your answer.

            Context:
            {context}

            User question: {question}

            Answer (cite sources):
            """;

        if (activity != null)
        {
            activity.SetTag("rag.context_length", context.Length);
            activity.SetTag("rag.prompt_length", augmentedPrompt.Length);
            activity.SetTag("rag.num_sources", results.Count);
        }

        return augmentedPrompt;
    }

    private async Task<string> GenerateAsync(
        string augmentedPrompt,
        List<(Document Document, double Score)> results,
        Activity parentActivity)
    {
        using var activity = LangfuseClient.Source.StartActivity(
            "generate-answer", ActivityKind.Internal, parentActivity.Context);

        if (activity != null)
        {
            LangfuseClient.SetGenerationAttributes(activity,
                model: _modelName,
                input: augmentedPrompt);
        }

        var response = await _chatClient.CompleteChatAsync(
            [new UserChatMessage(augmentedPrompt)]);

        var result = response.Value;
        var answer = result.Content[0].Text;

        if (activity != null)
        {
            LangfuseClient.SetGenerationAttributes(activity,
                model: _modelName,
                output: answer,
                inputTokens: result.Usage.InputTokenCount,
                outputTokens: result.Usage.OutputTokenCount);

            // Include source doc IDs in the generation span
            activity.SetTag("rag.source_doc_ids",
                string.Join(", ", results.Select(r => r.Document.Id)));
        }

        return answer;
    }

    private async Task<string> SimpleAnswer(string question)
    {
        var response = await _chatClient.CompleteChatAsync(
            [new UserChatMessage(question)]);
        return response.Value.Content[0].Text;
    }
}
