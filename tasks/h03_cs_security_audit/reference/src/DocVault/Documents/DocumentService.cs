namespace DocVault.Documents;

public sealed record Document(string Id, string OwnerId, string Title, IReadOnlyCollection<string> SharedWith);

public sealed class DocumentService
{
    private readonly Dictionary<string, Document> _docs;

    public DocumentService(IEnumerable<Document> docs) => _docs = docs.ToDictionary(d => d.Id);

    /// <summary>
    /// The document if <paramref name="requestingUserId"/> owns it or it has been shared with them;
    /// otherwise null (also null if it doesn't exist).
    /// </summary>
    public Document? Get(string requestingUserId, string documentId)
    {
        if (!_docs.TryGetValue(documentId, out var doc)) return null;
        return doc.OwnerId == requestingUserId || doc.SharedWith.Contains(requestingUserId) ? doc : null;
    }

    /// <summary>Documents the user owns or that are shared with them, by title.</summary>
    public IReadOnlyList<Document> ListFor(string userId) =>
        _docs.Values.Where(d => d.OwnerId == userId || d.SharedWith.Contains(userId)).OrderBy(d => d.Title).ToList();
}
