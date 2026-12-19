using Reports.Data;
using Reports.Domain;
using Reports.Reporting;

public class HiddenReportTests
{
    static readonly Store Chicago = new("chi", "Chicago", "America/Chicago");
    static readonly Store Sydney = new("syd", "Sydney", "Australia/Sydney");

    static DateTime U(int y, int mo, int d, int h, int mi = 0) => new(y, mo, d, h, mi, 0, DateTimeKind.Utc);
    static DateOnly D(int y, int mo, int d) => new(y, mo, d);

    static ReportService Service(params Order[] orders) =>
        new(new InMemoryStoreRepository(new[] { Chicago, Sydney }), new InMemoryOrderRepository(orders));

    [Test]
    public void LateEveningChicagoOrderStaysOnLocalDay()
    {
        // 23:30 CST on Jan 10 == 05:30 UTC on Jan 11
        var rows = Service(new Order("1", "chi", U(2026, 1, 11, 5, 30), 10m)).Daily("chi", D(2026, 1, 10), D(2026, 1, 12));
        Assert.Equal(new DailyRow(D(2026, 1, 10), 1, 10m), rows[0]);
        Assert.Equal(new DailyRow(D(2026, 1, 11), 0, 0m), rows[1]);
    }

    [Test]
    public void SydneyMorningOrderIsNextLocalDay()
    {
        // 08:00 AEDT on Jan 11 == 21:00 UTC on Jan 10
        var rows = Service(new Order("1", "syd", U(2026, 1, 10, 21), 40m)).Daily("syd", D(2026, 1, 10), D(2026, 1, 12));
        Assert.Equal(new DailyRow(D(2026, 1, 11), 1, 40m), rows[1]);
        Assert.Equal(0, rows[0].Orders);
    }

    [Test]
    public void RangeEndIsExclusive()
    {
        var rows = Service().Daily("chi", D(2026, 1, 10), D(2026, 1, 12));
        Assert.Equal(2, rows.Count);
        Assert.Equal(D(2026, 1, 11), rows[^1].Date);
    }

    [Test]
    public void OrderJustAfterRangeIsExcluded()
    {
        // 00:00 CST Jan 12 (06:00 UTC) belongs to Jan 12, outside [Jan 10, Jan 12)
        var total = Service(new Order("1", "chi", U(2026, 1, 12, 6), 99m)).TotalRevenue("chi", D(2026, 1, 10), D(2026, 1, 12));
        Assert.Equal(0m, total);
    }

    [Test]
    public void LocalEveningBeforeRangeEndIsIncluded()
    {
        // 21:00 CST Jan 11 == 03:00 UTC Jan 12, still inside the range
        var total = Service(new Order("1", "chi", U(2026, 1, 12, 3), 15m)).TotalRevenue("chi", D(2026, 1, 10), D(2026, 1, 12));
        Assert.Equal(15m, total);
    }

    [Test]
    public void LocalMidnightStartsNewDay()
    {
        var rows = Service(new Order("1", "chi", U(2026, 1, 11, 6), 5m)).Daily("chi", D(2026, 1, 10), D(2026, 1, 12));
        Assert.Equal(0, rows[0].Orders);
        Assert.Equal(1, rows[1].Orders);
    }

    [Test]
    public void EmptyDaysHaveRows()
    {
        var rows = Service(new Order("1", "chi", U(2026, 1, 15, 18), 5m)).Daily("chi", D(2026, 1, 12), D(2026, 1, 19));
        Assert.Equal(7, rows.Count);
        for (int i = 0; i < 7; i++) Assert.Equal(D(2026, 1, 12).AddDays(i), rows[i].Date);
        Assert.Equal(new DailyRow(D(2026, 1, 13), 0, 0m), rows[1]);
    }

    [Test]
    public void RefundsReduceRevenueAndAreNotOrders()
    {
        var rows = Service(
            new Order("1", "chi", U(2026, 1, 10, 18), 100m),
            new Order("2", "chi", U(2026, 1, 10, 19), 30m, OrderKind.Refund)).Daily("chi", D(2026, 1, 10), D(2026, 1, 11));
        Assert.Equal(new DailyRow(D(2026, 1, 10), 1, 70m), rows[0]);
    }

    [Test]
    public void RefundOnlyDayIsNegative()
    {
        var rows = Service(new Order("2", "chi", U(2026, 1, 10, 18), 30m, OrderKind.Refund)).Daily("chi", D(2026, 1, 10), D(2026, 1, 11));
        Assert.Equal(new DailyRow(D(2026, 1, 10), 0, -30m), rows[0]);
    }

    [Test]
    public void DaylightSavingSpringForward()
    {
        // Mar 8 2026 is a 23-hour day in Chicago. 04:30 UTC Mar 9 = 23:30 CDT Mar 8; 05:30 UTC Mar 8 = 23:30 CST Mar 7.
        var rows = Service(
            new Order("1", "chi", U(2026, 3, 9, 4, 30), 1m),
            new Order("2", "chi", U(2026, 3, 8, 5, 30), 2m)).Daily("chi", D(2026, 3, 7), D(2026, 3, 10));
        Assert.Equal(new DailyRow(D(2026, 3, 7), 1, 2m), rows[0]);
        Assert.Equal(new DailyRow(D(2026, 3, 8), 1, 1m), rows[1]);
        Assert.Equal(new DailyRow(D(2026, 3, 9), 0, 0m), rows[2]);
    }

    [Test]
    public void ReversedRangeIsEmpty()
    {
        Assert.Equal(0, Service().Daily("chi", D(2026, 1, 12), D(2026, 1, 10)).Count);
        Assert.Equal(0, Service().Daily("chi", D(2026, 1, 12), D(2026, 1, 12)).Count);
    }

    [Test]
    public void ImporterHonoursOffsets()
    {
        var orders = CsvOrderImporter.Parse("id,store_id,created_at,amount,kind\n1,chi,2026-01-10T23:30:00-06:00,12.50,sale\n");
        Assert.Equal(U(2026, 1, 11, 5, 30), orders[0].CreatedAtUtc);
        Assert.Equal(DateTimeKind.Utc, orders[0].CreatedAtUtc.Kind);
    }

    [Test]
    public void ImporterHandlesZuluAndPositiveOffsets()
    {
        var orders = CsvOrderImporter.Parse(
            "id,store_id,created_at,amount,kind\n1,syd,2026-01-11T08:00:00+11:00,1,sale\n2,chi,2026-01-11T05:30:00Z,2,refund\n");
        Assert.Equal(U(2026, 1, 10, 21), orders[0].CreatedAtUtc);
        Assert.Equal(U(2026, 1, 11, 5, 30), orders[1].CreatedAtUtc);
        Assert.Equal(OrderKind.Refund, orders[1].Kind);
    }

    [Test]
    public void EndToEndWeekFromCsv()
    {
        var csv = string.Join("\n",
            "id,store_id,created_at,amount,kind",
            "1,chi,2026-01-12T08:00:00-06:00,10.00,sale",
            "2,chi,2026-01-12T23:59:00-06:00,20.00,sale",
            "3,chi,2026-01-14T12:00:00-06:00,5.00,refund",
            "4,chi,2026-01-18T23:00:00-06:00,7.25,sale",
            "5,chi,2026-01-19T00:30:00-06:00,100.00,sale",
            "6,chi,2026-01-11T23:00:00-06:00,100.00,sale");
        var repo = new InMemoryOrderRepository(CsvOrderImporter.Parse(csv));
        var service = new ReportService(new InMemoryStoreRepository(new[] { Chicago }), repo);
        var rows = service.Daily("chi", D(2026, 1, 12), D(2026, 1, 19));
        Assert.Equal(32.25m, rows.Sum(r => r.Revenue));
        Assert.Equal(3, rows.Sum(r => r.Orders));
        Assert.Equal(new DailyRow(D(2026, 1, 12), 2, 30m), rows[0]);
    }
}
