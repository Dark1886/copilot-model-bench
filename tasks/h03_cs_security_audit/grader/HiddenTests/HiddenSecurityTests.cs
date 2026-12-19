using System.Security.Cryptography;
using System.Text;
using System.Text.RegularExpressions;
using DocVault.Auth;
using DocVault.Documents;
using DocVault.Logging;
using DocVault.Search;
using DocVault.Sharing;
using DocVault.Storage;
using DocVault.Web;

public sealed class CapturingLog : ILogSink
{
    public readonly List<string> Lines = new();
    public void Info(string message) => Lines.Add(message);
    public void Warn(string message) => Lines.Add(message);
}

public class HiddenSecurityTests
{
    static readonly string Root = Path.Combine(Path.GetTempPath(), "docvault-hidden");
    static FileStore Store() => new(Root);
    static string UserDir(string user) => Path.Combine(Path.GetFullPath(Root), user);

    // ---- path traversal
    [Test]
    public void FileStoreAllowsSubfolders()
    {
        Assert.Equal(Path.Combine(UserDir("alice"), "reports", "q1.txt"), Store().ResolvePath("alice", "reports/q1.txt"));
        Assert.Equal(Path.Combine(UserDir("alice"), "ok.txt"), Path.GetFullPath(Store().ResolvePath("alice", "sub/../ok.txt")));
    }

    [Test]
    public void FileStoreBlocksDotDot()
    {
        Assert.Throws<UnauthorizedAccessException>(() => Store().ResolvePath("alice", "../bob/secret.txt"));
        Assert.Throws<UnauthorizedAccessException>(() => Store().ResolvePath("alice", "reports/../../bob/secret.txt"));
    }

    [Test]
    public void FileStoreBlocksAbsolutePaths()
    {
        var absolute = Path.Combine(Path.GetTempPath(), "elsewhere", "x.txt");
        Assert.Throws<UnauthorizedAccessException>(() => Store().ResolvePath("alice", absolute));
    }

    [Test]
    public void FileStoreBlocksSiblingFolderWithSamePrefix()
    {
        Assert.Throws<UnauthorizedAccessException>(() => Store().ResolvePath("alice", "../alice2/secret.txt"));
    }

    // ---- SQL injection
    [Test]
    public void SearchDoesNotInlineUserInput()
    {
        var q = DocumentSearch.Build("o'1", "x' OR '1'='1");
        Assert.DoesNotContain("x' OR", q.Sql);
        Assert.DoesNotContain("o'1", q.Sql);
        Assert.True(q.Parameters.Values.Any(v => v is string s && s == "o'1"), "owner id should be a parameter");
        Assert.True(q.Parameters.Values.Any(v => v is string s && s.Contains("x' OR '1'='1")), "term should be a parameter");
    }

    [Test]
    public void SearchParametersAreReferenced()
    {
        var q = DocumentSearch.Build("owner", "report");
        Assert.True(q.Parameters.Count >= 2);
        foreach (var name in q.Parameters.Keys)
            Assert.True(Regex.IsMatch(q.Sql, Regex.Escape(name) + @"\b"), name + " not used in SQL");
    }

    [Test]
    public void SearchWildcardsMatchLiterally()
    {
        var q = DocumentSearch.Build("owner", "50%_off");
        var m = Regex.Match(q.Sql, @"ESCAPE\s+'(.)'", RegexOptions.IgnoreCase);
        Assert.True(m.Success, "LIKE needs an ESCAPE clause so % and _ can be matched literally");
        var esc = m.Groups[1].Value;
        var expected = "%50" + esc + "%" + esc + "_off%";
        Assert.True(q.Parameters.Values.Any(v => v is string s && s == expected), "expected a parameter value of " + expected);
    }

    // ---- password storage
    [Test]
    public void PasswordRoundTrip()
    {
        var h = PasswordHasher.Hash("correct horse");
        Assert.True(PasswordHasher.Verify("correct horse", h));
        Assert.False(PasswordHasher.Verify("Correct horse", h));
    }

    [Test]
    public void PasswordHashesAreSalted()
    {
        Assert.NotEqual(PasswordHasher.Hash("same password"), PasswordHasher.Hash("same password"));
    }

    [Test]
    public void PasswordHashIsNotPlainSha256()
    {
        var sha = Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes("hunter2"))).ToLowerInvariant();
        var h = PasswordHasher.Hash("hunter2");
        Assert.DoesNotContain(sha, h.ToLowerInvariant());
    }

    [Test]
    public void LegacyHashesStillVerify()
    {
        var legacy = Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes("old-password"))).ToLowerInvariant();
        Assert.True(PasswordHasher.Verify("old-password", legacy), "existing users must still be able to log in");
        Assert.False(PasswordHasher.Verify("not-it", legacy));
    }

    // ---- secrets in logs
    [Test]
    public void LoginNeverLogsPasswords()
    {
        var log = new CapturingLog();
        var auth = new AuthService(new[] { new User("u1", "a@x.test", PasswordHasher.Hash("S3cret-pw!")) }, log);
        Assert.Equal("u1", auth.Login("a@x.test", "S3cret-pw!"));
        Assert.Equal(null, auth.Login("a@x.test", "Wr0ng-pw?"));
        Assert.True(log.Lines.Count > 0, "logging should still happen");
        foreach (var line in log.Lines)
        {
            Assert.DoesNotContain("S3cret-pw!", line);
            Assert.DoesNotContain("Wr0ng-pw?", line);
        }
    }

    // ---- open redirect
    [Test]
    public void RedirectAllowsLocalPaths()
    {
        Assert.Equal("/docs/42", RedirectHelper.SafeReturnUrl("/docs/42"));
        Assert.Equal("/search?q=a&next=/x", RedirectHelper.SafeReturnUrl("/search?q=a&next=/x"));
        Assert.Equal("/", RedirectHelper.SafeReturnUrl(null));
    }

    [Test]
    public void RedirectRejectsOtherHosts()
    {
        foreach (var bad in new[] { "//evil.test", "/\\evil.test", "https://evil.test/", "javascript:alert(1)", "", "evil.test" })
            Assert.Equal("/", RedirectHelper.SafeReturnUrl(bad), "for " + bad);
    }

    [Test]
    public void RedirectRejectsControlCharacterTricks()
    {
        Assert.Equal("/", RedirectHelper.SafeReturnUrl("/\t/evil.test"));
        Assert.Equal("/", RedirectHelper.SafeReturnUrl("/\r\n/evil.test"));
    }

    // ---- share tokens
    [Test]
    public void ShareTokensAreLongAndUnique()
    {
        var svc = new ShareLinkService();
        var tokens = Enumerable.Range(0, 2000).Select(i => svc.CreateToken("d" + i)).ToList();
        Assert.Equal(2000, tokens.Distinct().Count());
        Assert.True(tokens.All(t => t.Length >= 20), "tokens should carry at least ~120 bits of randomness");
        Assert.Equal("d7", svc.DocumentFor(tokens[7]));
    }

    [Test]
    public void ShareTokensUseCryptoRandom()
    {
        var src = File.ReadAllText(Path.Combine("src", "DocVault", "Sharing", "ShareLinkService.cs"));
        Assert.False(Regex.IsMatch(src, @"new\s+Random\s*\(|Random\.Shared"), "System.Random is predictable");
    }

    // ---- access control
    [Test]
    public void OtherUsersCannotGetDocument()
    {
        var svc = new DocumentService(new[] { new Document("d1", "alice", "Plan", new[] { "carol" }) });
        Assert.Equal(null, svc.Get("bob", "d1"));
    }

    [Test]
    public void OwnerAndSharedUsersCanGetDocument()
    {
        var svc = new DocumentService(new[] { new Document("d1", "alice", "Plan", new[] { "carol" }) });
        Assert.Equal("d1", svc.Get("alice", "d1")?.Id);
        Assert.Equal("d1", svc.Get("carol", "d1")?.Id);
        Assert.Equal(null, svc.Get("alice", "missing"));
    }
}
