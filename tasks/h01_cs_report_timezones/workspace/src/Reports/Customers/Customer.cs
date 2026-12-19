namespace Reports.Customers;

public sealed record Customer(string Id, string Email, string HomeStoreId, DateTime SignedUpUtc);
