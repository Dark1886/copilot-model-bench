namespace Reports.Reporting;

/// <param name="Date">Local calendar date in the store's time zone.</param>
/// <param name="Orders">Number of sales that day (refunds are not orders).</param>
/// <param name="Revenue">Sales minus refunds that day.</param>
public sealed record DailyRow(DateOnly Date, int Orders, decimal Revenue);
