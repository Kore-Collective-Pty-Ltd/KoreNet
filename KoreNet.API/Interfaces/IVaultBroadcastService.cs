namespace KoreNet.API.Interfaces
{
    public interface IVaultBroadcastService
    {
        Task<bool> BroadcastTransactionAsync(string transactionData, string network);
        Task<string> GetTransactionStatusAsync(string transactionId, string network);
    }
}
