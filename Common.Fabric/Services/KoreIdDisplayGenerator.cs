using System;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.Services;

namespace Common.Fabric.Services
{
    public interface IKoreIdDisplayGenerator
    {
        Task<string> GenerateDisplayIdAsync(string idType = "01", string currency = "EUR");
        Task<bool> ValidateDisplayIdAsync(string displayId);
        Task<string> GenerateVaultDisplayIdAsync();
        Task<string> GenerateTransactionDisplayIdAsync();
        Task<string> GenerateMessageDisplayIdAsync();
    }

    public class KoreIdDisplayGenerator : IKoreIdDisplayGenerator
    {
        private readonly IKoreIdService _koreIdService;
        private readonly ILogger<KoreIdDisplayGenerator> _logger;

        public KoreIdDisplayGenerator(IKoreIdService koreIdService, ILogger<KoreIdDisplayGenerator> logger)
        {
            _koreIdService = koreIdService;
            _logger = logger;
        }

        public async Task<string> GenerateDisplayIdAsync(string idType = "01", string currency = "EUR")
        {
            try
            {
                var displayId = _koreIdService.GenerateDisplayId("dummy");
                _logger.LogInformation("Generated KoreID Display: {DisplayId}", displayId);
                return displayId;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to generate KoreID Display");
                throw;
            }
        }

        public async Task<bool> ValidateDisplayIdAsync(string displayId)
        {
            return _koreIdService.ValidateKoreId(displayId);
        }

        public async Task<string> GenerateVaultDisplayIdAsync()
        {
            return await GenerateDisplayIdAsync("02"); // Vault type
        }

        public async Task<string> GenerateTransactionDisplayIdAsync()
        {
            return await GenerateDisplayIdAsync("03"); // Transaction type
        }

        public async Task<string> GenerateMessageDisplayIdAsync()
        {
            return await GenerateDisplayIdAsync("04"); // Message type
        }
    }
}
