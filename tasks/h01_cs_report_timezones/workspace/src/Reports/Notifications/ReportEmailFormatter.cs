using System.Globalization;
using System.Text;
using Reports.Reporting;

namespace Reports.Notifications;

public static class ReportEmailFormatter
{
    public static string Format(string storeName, IReadOnlyList<DailyRow> rows)
    {
        var sb = new StringBuilder();
        sb.AppendLine($"Daily sales - {storeName}");
        foreach (var r in rows)
            sb.AppendLine(string.Format(CultureInfo.InvariantCulture, "{0:yyyy-MM-dd}  {1,4} orders  {2,10:0.00}", r.Date, r.Orders, r.Revenue));
        sb.AppendLine(string.Format(CultureInfo.InvariantCulture, "Total {0:0.00}", rows.Sum(r => r.Revenue)));
        return sb.ToString();
    }
}
