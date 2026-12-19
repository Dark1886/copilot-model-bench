using System.Security.Cryptography;

namespace DocVault.Sharing;

public sealed class ShareLinkService
{
    private readonly Dictionary<string, string> _tokenToDocument = new();

    public string CreateToken(string documentId)
    {
        var token = Convert.ToBase64String(RandomNumberGenerator.GetBytes(24)).TrimEnd('=').Replace('+', '-').Replace('/', '_');
        _tokenToDocument[token] = documentId;
        return token;
    }

    public string? DocumentFor(string token) => _tokenToDocument.TryGetValue(token, out var id) ? id : null;
}
