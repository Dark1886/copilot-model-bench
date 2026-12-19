using System.Globalization;
using Reports.Domain;

namespace Reports.Data;

/// <summary>
/// Parses the nightly POS export.
/// Columns: id,store_id,created_at,amount,kind
/// created_at is ISO 8601 with a UTC offset, e.g. "2026-01-10T23:30:00-06:00" or "2026-01-11T05:30:00Z".
/// amount uses '.' as the decimal separator. kind is "sale" or "refund".
/// The returned orders have CreatedAtUtc in UTC (DateTimeKind.Utc).
/// </summary>
public static class CsvOrderImporter
{
    public static IReadOnlyList<Order> Parse(string csv)
    {
        var result = new List<Order>();
        var lines = csv.Split('\n', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries);
        foreach (var line in lines.Skip(1))
        {
            var cols = line.Split(',');
            var local = DateTime.ParseExact(cols[2].Substring(0, 19), "yyyy-MM-ddTHH:mm:ss", CultureInfo.InvariantCulture);
            var createdAt = DateTime.SpecifyKind(local, DateTimeKind.Utc);
            var amount = decimal.Parse(cols[3], CultureInfo.InvariantCulture);
            var kind = cols[4].Trim().Equals("refund", StringComparison.OrdinalIgnoreCase) ? OrderKind.Refund : OrderKind.Sale;
            result.Add(new Order(cols[0], cols[1], createdAt, amount, kind));
        }
        return result;
    }
}
