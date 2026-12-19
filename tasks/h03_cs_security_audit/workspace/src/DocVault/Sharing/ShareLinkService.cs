namespace DocVault.Sharing;

/// <summary>Anyone holding a share token can read the document, so tokens must be unguessable.</summary>
public sealed class ShareLinkService
{
    private readonly Dictionary<string, string> _tokenToDocument = new();

    public string CreateToken(string documentId)
    {
        var token = new Random().Next().ToString("x8");
        _tokenToDocument[token] = documentId;
        return token;
    }

    public string? DocumentFor(string token) => _tokenToDocument.TryGetValue(token, out var id) ? id : null;
}
