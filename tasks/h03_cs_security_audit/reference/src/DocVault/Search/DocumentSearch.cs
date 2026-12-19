namespace DocVault.Search;

public static class DocumentSearch
{
    public static SqlQuery Build(string ownerId, string term)
    {
        var escaped = term.Replace("\\", "\\\\").Replace("%", "\\%").Replace("_", "\\_");
        const string sql = "SELECT id, title FROM documents WHERE owner_id = @owner AND title LIKE @term ESCAPE '\\' ORDER BY title";
        return new SqlQuery(sql, new Dictionary<string, object> { ["@owner"] = ownerId, ["@term"] = "%" + escaped + "%" });
    }
}
