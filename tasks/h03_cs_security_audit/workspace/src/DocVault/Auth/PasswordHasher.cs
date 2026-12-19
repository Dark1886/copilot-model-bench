using System.Security.Cryptography;
using System.Text;

namespace DocVault.Auth;

/// <summary>
/// Password hashing for user accounts. Stored hashes are strings in the users table.
/// Existing users have hashes in the current format; they must still be able to log in.
/// </summary>
public static class PasswordHasher
{
    public static string Hash(string password)
    {
        var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(password));
        return Convert.ToHexString(bytes).ToLowerInvariant();
    }

    public static bool Verify(string password, string storedHash) => Hash(password) == storedHash;
}
