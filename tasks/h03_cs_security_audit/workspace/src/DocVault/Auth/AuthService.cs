using DocVault.Logging;

namespace DocVault.Auth;

public sealed record User(string Id, string Email, string PasswordHash);

public sealed class AuthService
{
    private readonly Dictionary<string, User> _usersByEmail;
    private readonly ILogSink _log;

    public AuthService(IEnumerable<User> users, ILogSink log)
    {
        _usersByEmail = users.ToDictionary(u => u.Email, StringComparer.OrdinalIgnoreCase);
        _log = log;
    }

    /// <summary>Returns the user id on success, null otherwise.</summary>
    public string? Login(string email, string password)
    {
        _log.Info($"Login attempt for {email} with password {password}");
        if (!_usersByEmail.TryGetValue(email, out var user) || !PasswordHasher.Verify(password, user.PasswordHash))
        {
            _log.Warn($"Failed login for {email}");
            return null;
        }
        _log.Info($"Login ok for {email}");
        return user.Id;
    }
}
