namespace DocVault.Search;

/// <summary>SQL text plus named parameters (names include the leading '@'), executed by the data layer.</summary>
public sealed record SqlQuery(string Sql, IReadOnlyDictionary<string, object> Parameters);
