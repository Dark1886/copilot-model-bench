using Reports.Data;
using Reports.Domain;
using Reports.Time;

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

    public IReadOnlyList<DailyRow> Daily(string storeId, DateOnly from, DateOnly to)
    {
        var store = _stores.Get(storeId);
        if (to <= from) return Array.Empty<DailyRow>();
        var startUtc = StoreClock.LocalMidnightUtc(from, store);
        var endUtc = StoreClock.LocalMidnightUtc(to, store);

        var byDay = _orders.GetOrders(storeId)
            .Where(o => o.CreatedAtUtc >= startUtc && o.CreatedAtUtc < endUtc)
            .GroupBy(o => DateOnly.FromDateTime(StoreClock.ToStoreLocal(o.CreatedAtUtc, store)))
            .ToDictionary(g => g.Key, g => g.ToList());

        var rows = new List<DailyRow>();
        for (var d = from; d < to; d = d.AddDays(1))
        {
            var list = byDay.TryGetValue(d, out var l) ? l : new List<Order>();
            rows.Add(new DailyRow(d,
                list.Count(o => o.Kind == OrderKind.Sale),
                list.Sum(o => o.Kind == OrderKind.Refund ? -o.Amount : o.Amount)));
        }
        return rows;
    }

    public decimal TotalRevenue(string storeId, DateOnly from, DateOnly to) =>
        Daily(storeId, from, to).Sum(r => r.Revenue);
}
