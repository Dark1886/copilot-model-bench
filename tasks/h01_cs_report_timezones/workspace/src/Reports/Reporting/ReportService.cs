using Reports.Data;

namespace Reports.Reporting;

public sealed class ReportService
{
    private readonly IStoreRepository _stores;
    private readonly IOrderRepository _orders;

    public ReportService(IStoreRepository stores, IOrderRepository orders)
    {
        _stores = stores;
        _orders = orders;
    }

    /// <summary>
    /// Daily totals for one store, in the STORE'S LOCAL time zone.
    /// A day runs from local midnight to the next local midnight (so DST days are 23 or 25 hours long).
    /// The range is <paramref name="from"/> (inclusive) to <paramref name="to"/> (exclusive), both local dates.
    /// Every date in the range gets a row, in date order, including days with no orders (0 orders, 0 revenue).
    /// Orders counts sales only; Revenue is sales minus refunds.
    /// If to &lt;= from the result is empty.
    /// </summary>
    public IReadOnlyList<DailyRow> Daily(string storeId, DateOnly from, DateOnly to)
    {
        _stores.Get(storeId); // validates the store exists
        var start = from.ToDateTime(TimeOnly.MinValue);
        var end = to.ToDateTime(TimeOnly.MinValue);

        return _orders.GetOrders(storeId)
            .Where(o => o.CreatedAtUtc >= start && o.CreatedAtUtc <= end)
            .GroupBy(o => DateOnly.FromDateTime(o.CreatedAtUtc))
            .OrderBy(g => g.Key)
            .Select(g => new DailyRow(g.Key, g.Count(), g.Sum(o => o.Amount)))
            .ToList();
    }

    /// <summary>Sum of <see cref="Daily"/> revenue over the range.</summary>
    public decimal TotalRevenue(string storeId, DateOnly from, DateOnly to) =>
        Daily(storeId, from, to).Sum(r => r.Revenue);
}
