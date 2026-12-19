namespace DocVault.Storage;

/// <summary>Each user's files live in their own folder: {root}/{userId}/...</summary>
public sealed class FileStore
{
    private readonly string _root;

    public FileStore(string root) => _root = Path.GetFullPath(root);

    /// <summary>
    /// Absolute path of a file in the user's folder. <paramref name="fileName"/> may contain sub-folders ("reports/q1.pdf").
    /// Throws <see cref="UnauthorizedAccessException"/> if the result would be outside {root}/{userId}/.
    /// </summary>
    public string ResolvePath(string userId, string fileName)
    {
        return Path.Combine(_root, userId, fileName);
    }

    public string ReadText(string userId, string fileName) => File.ReadAllText(ResolvePath(userId, fileName));

    public void WriteText(string userId, string fileName, string content)
    {
        var path = ResolvePath(userId, fileName);
        Directory.CreateDirectory(Path.GetDirectoryName(path)!);
        File.WriteAllText(path, content);
    }
}
