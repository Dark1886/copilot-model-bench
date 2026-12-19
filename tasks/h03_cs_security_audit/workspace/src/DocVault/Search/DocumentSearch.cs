namespace DocVault.Search;

public static class DocumentSearch
{
    /// <summary>
    /// Query for the owner's documents whose title contains <paramref name="term"/>.
    /// Wildcard characters typed by the user ('%' and '_') must match literally.
    /// </summary>
    public static SqlQuery Build(string ownerId, string term)
    {
        var sql = "SELECT id, title FROM documents WHERE owner_id = '" + ownerId + "' AND title LIKE '%" + term + "%' ORDER BY title";
        return new SqlQuery(sql, new Dictionary<string, object>());
    }
}
