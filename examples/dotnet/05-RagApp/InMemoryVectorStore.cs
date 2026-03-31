using System.ClientModel;
using Azure.AI.OpenAI;
using OpenAI.Embeddings;

namespace LangfuseTraining.RagApp;

/// <summary>
/// Simple in-memory vector store that uses Azure OpenAI embeddings for document search.
/// Stores float[] vectors and performs cosine similarity search.
/// </summary>
public class InMemoryVectorStore
{
    private readonly EmbeddingClient _embeddingClient;
    private readonly List<(Document Document, float[] Embedding)> _store = new();

    public InMemoryVectorStore(AzureOpenAIClient openAiClient, string embeddingDeployment)
    {
        _embeddingClient = openAiClient.GetEmbeddingClient(embeddingDeployment);
    }

    /// <summary>
    /// Generates embeddings for all documents and stores them in memory.
    /// </summary>
    public async Task IndexDocumentsAsync(List<Document> documents)
    {
        Console.WriteLine($"Indexing {documents.Count} documents...");

        for (int i = 0; i < documents.Count; i++)
        {
            var doc = documents[i];
            // Embed the document content (title + content for better search)
            var textToEmbed = $"{doc.Title}: {doc.Content}";
            var embedding = await GenerateEmbeddingAsync(textToEmbed);
            _store.Add((doc, embedding));

            Console.Write($"\r  Indexed {i + 1}/{documents.Count} documents");
        }

        Console.WriteLine(" - Done!");
    }

    /// <summary>
    /// Searches for the top-k most similar documents to the query.
    /// Returns documents with their similarity scores.
    /// </summary>
    public async Task<List<(Document Document, double Score)>> SearchAsync(string query, int topK = 3)
    {
        var queryEmbedding = await GenerateEmbeddingAsync(query);

        var scored = _store
            .Select(item => (item.Document, Score: CosineSimilarity(queryEmbedding, item.Embedding)))
            .OrderByDescending(x => x.Score)
            .Take(topK)
            .ToList();

        return scored;
    }

    private async Task<float[]> GenerateEmbeddingAsync(string text)
    {
        var response = await _embeddingClient.GenerateEmbeddingAsync(text);
        return response.Value.ToFloats().ToArray();
    }

    /// <summary>
    /// Computes cosine similarity between two vectors.
    /// Returns a value between -1 and 1, where 1 means identical direction.
    /// </summary>
    private static double CosineSimilarity(float[] a, float[] b)
    {
        double dotProduct = 0, normA = 0, normB = 0;
        for (int i = 0; i < a.Length; i++)
        {
            dotProduct += a[i] * b[i];
            normA += a[i] * a[i];
            normB += b[i] * b[i];
        }

        var denominator = Math.Sqrt(normA) * Math.Sqrt(normB);
        return denominator == 0 ? 0 : dotProduct / denominator;
    }
}
