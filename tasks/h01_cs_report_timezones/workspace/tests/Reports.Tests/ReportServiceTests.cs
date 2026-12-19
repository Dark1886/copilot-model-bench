using Reports.Data;
using Reports.Domain;
using Reports.Reporting;

public class ReportServiceTests
{
    private static readonly Store Utc = new("utc", "London HQ", "UTC");

    [Test]
    public void SingleSaleInUtcStore()
    {
        var orders = new InMemoryOrderRepository(new[]
        {
            new Order("1", "utc", new DateTime(2026, 1, 10, 12, 0, 0, DateTimeKind.Utc), 25m),
        });
        var service = new ReportService(new InMemoryStoreRepository(new[] { Utc }), orders);

        var rows = service.Daily("utc", new DateOnly(2026, 1, 10), new DateOnly(2026, 1, 11));

        Assert.Equal(1, rows.Count);
        Assert.Equal(new DailyRow(new DateOnly(2026, 1, 10), 1, 25m), rows[0]);
    }
}
