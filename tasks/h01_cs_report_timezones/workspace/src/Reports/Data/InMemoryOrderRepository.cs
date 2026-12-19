using Reports.Domain;

namespace Reports.Data;

public sealed class InMemoryOrderRepository : IOrderRepository
{
    private readonly List<Order> _orders = new();

    public InMemoryOrderRepository(IEnumerable<Order>? orders = null)
    {
        if (orders != null) _orders.AddRange(orders);
    }

    public void Add(Order order) => _orders.Add(order);

    public void AddRange(IEnumerable<Order> orders) => _orders.AddRange(orders);

    public IEnumerable<Order> GetOrders(string storeId) => _orders.Where(o => o.StoreId == storeId);
}
