namespace Kore.ISO20022.Repositories;

public interface ITransactionRepository
{
    Task SaveTransactionAsync(string transactionId, object data);
    Task<object?> GetTransactionAsync(string transactionId);
}

public class TransactionRepository : ITransactionRepository
{
    public Task SaveTransactionAsync(string transactionId, object data)
    {
        return Task.CompletedTask;
    }
    
    public Task<object?> GetTransactionAsync(string transactionId)
    {
        return Task.FromResult<object?>(null);
    }
}
