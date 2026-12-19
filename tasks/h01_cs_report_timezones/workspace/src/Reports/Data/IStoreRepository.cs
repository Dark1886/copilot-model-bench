using Reports.Domain;

namespace Reports.Data;

public interface IStoreRepository
{
    /// <exception cref="KeyNotFoundException">Unknown store id.</exception>
    Store Get(string storeId);
}
