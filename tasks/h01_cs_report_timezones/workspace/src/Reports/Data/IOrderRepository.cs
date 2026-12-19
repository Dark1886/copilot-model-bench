using Reports.Domain;

namespace Reports.Data;

public interface IOrderRepository
{
    IEnumerable<Order> GetOrders(string storeId);
}
