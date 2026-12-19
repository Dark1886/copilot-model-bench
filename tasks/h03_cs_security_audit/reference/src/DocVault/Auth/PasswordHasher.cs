using System.Globalization;
using System.Security.Cryptography;
using System.Text;

namespace DocVault.Auth;

public static class PasswordHasher
{
    private const int Iterations = 210_000;
    private const int SaltSize = 16;
    private const int KeySize = 32;

    // Format: pbkdf2-sha256$<iterations>$<salt b64>$<hash b64>
    public static string Hash(string password)
    {
        var salt = RandomNumberGenerator.GetBytes(SaltSize);
        var key = Rfc2898DeriveBytes.Pbkdf2(password, salt, Iterations, HashAlgorithmName.SHA256, KeySize);
        return string.Join('$', "pbkdf2-sha256", Iterations.ToString(CultureInfo.InvariantCulture),
                           Convert.ToBase64String(salt), Convert.ToBase64String(key));
    }

    public static bool Verify(string password, string storedHash)
    {
        var parts = storedHash.Split('$');
        if (parts.Length == 4 && parts[0] == "pbkdf2-sha256")
        {
            var iterations = int.Parse(parts[1], CultureInfo.InvariantCulture);
            var salt = Convert.FromBase64String(parts[2]);
            var expected = Convert.FromBase64String(parts[3]);
            var actual = Rfc2898DeriveBytes.Pbkdf2(password, salt, iterations, HashAlgorithmName.SHA256, expected.Length);
            return CryptographicOperations.FixedTimeEquals(actual, expected);
        }
        // Legacy unsalted SHA-256 hex; callers should re-hash on successful login.
        var legacy = SHA256.HashData(Encoding.UTF8.GetBytes(password));
        try
        {
            return CryptographicOperations.FixedTimeEquals(legacy, Convert.FromHexString(storedHash));
        }
        catch (FormatException)
        {
            return false;
        }
    }
}
