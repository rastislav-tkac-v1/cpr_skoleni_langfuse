using System.Text.Json;

namespace LangfuseTraining.RagApp;

/// <summary>
/// Loads documents from the knowledge-base.json file in the repo's data/ directory.
/// </summary>
public record Document(string Id, string Title, string Content, string Category);

public static class DocumentLoader
{
    /// <summary>
    /// Loads documents from ../../data/knowledge-base.json relative to examples/dotnet/.
    /// </summary>
    public static List<Document> LoadDocuments()
    {
        // Try multiple paths to find the knowledge base
        var candidatePaths = new[]
        {
            Path.GetFullPath(Path.Combine(Directory.GetCurrentDirectory(), "..", "..", "data", "knowledge-base.json")),
            Path.GetFullPath(Path.Combine(AppContext.BaseDirectory, "..", "..", "..", "..", "..", "..", "data", "knowledge-base.json")),
        };

        string? jsonPath = candidatePaths.FirstOrDefault(File.Exists);

        if (jsonPath == null)
            throw new FileNotFoundException(
                $"knowledge-base.json not found. Tried: {string.Join(", ", candidatePaths)}");

        Console.WriteLine($"Loading documents from: {jsonPath}");

        var json = File.ReadAllText(jsonPath);
        var docs = JsonSerializer.Deserialize<List<JsonDocument>>(json)
            ?? throw new InvalidOperationException("Failed to parse knowledge-base.json");

        var documents = new List<Document>();
        foreach (var item in docs)
        {
            var root = item.RootElement;
            documents.Add(new Document(
                Id: root.GetProperty("id").GetString() ?? "",
                Title: root.GetProperty("title").GetString() ?? "",
                Content: root.GetProperty("content").GetString() ?? "",
                Category: root.GetProperty("category").GetString() ?? ""
            ));
            item.Dispose();
        }

        return documents;
    }
}
