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
<<<<<<< HEAD
        private readonly IKoreIdService _koreIdService;
        private readonly ILogger<KoreIdDisplayGenerator> _logger;

        public KoreIdDisplayGenerator(IKoreIdService koreIdService, ILogger<KoreIdDisplayGenerator> logger)
        {
            _koreIdService = koreIdService;
=======
        private readonly IKoreIdDisplayService _displayService;
        private readonly ILogger<KoreIdDisplayGenerator> _logger;

        public KoreIdDisplayGenerator(IKoreIdDisplayService displayService, ILogger<KoreIdDisplayGenerator> logger)
        {
            _displayService = displayService;
>>>>>>> origin/devin/1751987623-production-blockchain-transfers
            _logger = logger;
        }

        public async Task<string> GenerateDisplayIdAsync(string idType = "01", string currency = "EUR")
        {
            try
            {
<<<<<<< HEAD
                var displayId = await _koreIdService.GenerateKoreIdDisplayAsync(idType, null, currency);
=======
                var displayId = await _displayService.GenerateKoreIdDisplayAsync(idType, null, currency);
>>>>>>> origin/devin/1751987623-production-blockchain-transfers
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
<<<<<<< HEAD
            return await _koreIdService.ValidateKoreIdDisplayAsync(displayId);
=======
            return await _displayService.ValidateKoreIdDisplayAsync(displayId);
>>>>>>> origin/devin/1751987623-production-blockchain-transfers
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
