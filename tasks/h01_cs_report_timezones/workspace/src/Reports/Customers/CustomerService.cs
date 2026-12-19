namespace Reports.Customers;

public sealed class CustomerService
{
    private readonly List<Customer> _customers = new();

    public void Add(Customer c) => _customers.Add(c);

    public IEnumerable<Customer> ForStore(string storeId) =>
        _customers.Where(c => c.HomeStoreId == storeId).OrderBy(c => c.SignedUpUtc);

    public int SignupsSince(DateTime utc) => _customers.Count(c => c.SignedUpUtc >= utc);
}
