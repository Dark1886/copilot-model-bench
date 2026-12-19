using Reports.Domain;

namespace Reports.Data;

public sealed class InMemoryStoreRepository : IStoreRepository
{
    private readonly Dictionary<string, Store> _stores;

    public InMemoryStoreRepository(IEnumerable<Store> stores) =>
        _stores = stores.ToDictionary(s => s.Id);

    public Store Get(string storeId) =>
        _stores.TryGetValue(storeId, out var store) ? store : throw new KeyNotFoundException(storeId);
}
