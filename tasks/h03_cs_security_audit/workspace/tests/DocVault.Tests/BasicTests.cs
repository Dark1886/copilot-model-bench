using DocVault.Auth;
using DocVault.Formatting;
using DocVault.Storage;

public class BasicTests
{
    [Test]
    public void PasswordRoundTrip()
    {
        var hash = PasswordHasher.Hash("correct horse");
        Assert.True(PasswordHasher.Verify("correct horse", hash));
        Assert.False(PasswordHasher.Verify("wrong", hash));
    }

    [Test]
    public void ResolvesFileInUserFolder()
    {
        var root = Path.Combine(Path.GetTempPath(), "docvault-tests");
        var path = new FileStore(root).ResolvePath("alice", "reports/q1.txt");
        Assert.Equal(Path.Combine(Path.GetFullPath(root), "alice", "reports", "q1.txt"), path);
    }

    [Test]
    public void FormatsSizes() => Assert.Equal("1.5 KB", SizeFormatter.Format(1536));
}
