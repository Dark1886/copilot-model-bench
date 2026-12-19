using Reports.Domain;

namespace Reports.Time;

public static class StoreClock
{
    /// <summary>Converts a UTC instant to the store's local wall-clock time.</summary>
    public static DateTime ToStoreLocal(DateTime utc, Store store)
    {
        if (utc.Kind != DateTimeKind.Utc) throw new ArgumentException("Expected a UTC DateTime", nameof(utc));
        var tz = TimeZoneInfo.FindSystemTimeZoneById(store.TimeZoneId);
        return TimeZoneInfo.ConvertTimeFromUtc(utc, tz);
    }

    /// <summary>The UTC instant at which the given local date starts (local midnight) in the store's time zone.</summary>
    public static DateTime LocalMidnightUtc(DateOnly date, Store store)
    {
        var tz = TimeZoneInfo.FindSystemTimeZoneById(store.TimeZoneId);
        var local = DateTime.SpecifyKind(date.ToDateTime(TimeOnly.MinValue), DateTimeKind.Unspecified);
        return TimeZoneInfo.ConvertTimeToUtc(local, tz);
    }
}
