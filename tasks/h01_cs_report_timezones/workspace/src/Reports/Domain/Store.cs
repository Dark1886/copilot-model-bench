namespace Reports.Domain;

/// <summary>A physical store. <see cref="TimeZoneId"/> is an IANA id such as "America/Chicago".</summary>
public sealed record Store(string Id, string Name, string TimeZoneId);
