using KoreNet.API.Interfaces;

namespace KoreNet.API.Services
{
    public class VaultBroadcastService : IVaultBroadcastService
    {
        private readonly ILogger<VaultBroadcastService> _logger;

        public VaultBroadcastService(ILogger<VaultBroadcastService> logger)
        {
            _logger = logger;
        }

        public async Task<bool> BroadcastTransactionAsync(string transactionData, string network)
        {
            _logger.LogInformation($"Broadcasting transaction to {network} network");

            _logger.LogWarning("Service method not fully integrated; returning default value.");
            return true;
        }

        public async Task<string> GetTransactionStatusAsync(string transactionId, string network)
        {
            _logger.LogInformation($"Getting transaction status for {transactionId} on {network}");

            _logger.LogWarning("Service method not fully integrated; returning default value.");
            return Guid.NewGuid().ToString();
        }
    }
}
