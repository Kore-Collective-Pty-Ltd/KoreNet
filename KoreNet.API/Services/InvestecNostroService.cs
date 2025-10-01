using KoreNet.API.Controllers;
using KoreNet.API.Models;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Common.Fabric.Services;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services
{
    public class InvestecNostroService : IInvestecNostroService
    {
        private readonly IAuditTrail _auditTrail;
        private readonly IEncryptionService _encryption;
        private readonly IKoreIdService _koreIdService;
        private readonly ILogger<InvestecNostroService> _logger;

        public InvestecNostroService(
            IAuditTrail auditTrail,
            IEncryptionService encryption,
            IKoreIdService koreIdService,
            ILogger<InvestecNostroService> logger)
        {
            _auditTrail = auditTrail;
            _encryption = encryption;
            _koreIdService = koreIdService;
            _logger = logger;
        }

        public async Task<InvestecTransferResult> ExecuteTransferAsync(InvestecTransferRequest request)
        {
            await _auditTrail.LogAsync("InvestecTransferExecution", new
            {
                transferId = request.TransferId,
                amount = request.Amount,
                priority = request.Priority,
                settlementMode = request.SettlementMode
            });

            if (request.Amount > 5000000000m)
            {
                return new InvestecTransferResult
                {
                    Success = false,
                    Error = "Transaction exceeds maximum ZAR limit of 5B per transaction",
                    TransferId = request.TransferId
                };
            }

            var dailyTotal = await GetDailyInvestecTotalAsync();
            if (dailyTotal + (double)request.Amount > 10000000000.0)
            {
                return new InvestecTransferResult
                {
                    Success = false,
                    Error = "Transaction would exceed daily ZAR limit of 10B",
                    TransferId = request.TransferId
                };
            }

            var executionReference = await ProcessInvestecT0SettlementAsync(request);

            var result = new InvestecTransferResult
            {
                Success = true,
                TransferId = request.TransferId,
                Amount = request.Amount,
                Priority = request.Priority,
                SettlementMode = request.SettlementMode,
                ExecutionReference = executionReference,
                Timestamp = DateTime.UtcNow.ToString("o")
            };

            await _auditTrail.LogAsync("InvestecTransferCompleted", new
            {
                transferId = request.TransferId,
                executionReference,
                amount = request.Amount
            });

            return result;
        }

        private async Task<double> GetDailyInvestecTotalAsync()
        {
            await Task.Delay(1);
            return 0; // Mock implementation
        }

        private async Task<string> ProcessInvestecT0SettlementAsync(InvestecTransferRequest request)
        {
            await Task.Delay(100);
            return $"INVESTEC_T0_{request.Priority}_{DateTime.UtcNow:yyyyMMdd}_{_koreIdService.GenerateTransactionKoreId()[..8]}";
        }
    }
}
