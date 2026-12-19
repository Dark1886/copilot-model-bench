namespace DocVault.Storage;

public sealed class FileStore
{
    private readonly string _root;

    public FileStore(string root) => _root = Path.GetFullPath(root);

    public string ResolvePath(string userId, string fileName)
    {
        if (string.IsNullOrEmpty(fileName) || Path.IsPathRooted(fileName))
            throw new UnauthorizedAccessException("Invalid file name");
        var userDir = Path.GetFullPath(Path.Combine(_root, userId)) + Path.DirectorySeparatorChar;
        var full = Path.GetFullPath(Path.Combine(userDir, fileName));
        var comparison = OperatingSystem.IsWindows() ? StringComparison.OrdinalIgnoreCase : StringComparison.Ordinal;
        if (!full.StartsWith(userDir, comparison))
            throw new UnauthorizedAccessException("Path is outside the user's folder");
        return full;
    }

    public string ReadText(string userId, string fileName) => File.ReadAllText(ResolvePath(userId, fileName));

    public void WriteText(string userId, string fileName, string content)
    {
        var path = ResolvePath(userId, fileName);
        Directory.CreateDirectory(Path.GetDirectoryName(path)!);
        File.WriteAllText(path, content);
    }
}
