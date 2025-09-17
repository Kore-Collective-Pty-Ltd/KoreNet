using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;
using Common.Fabric.Services;
using KoreNet.API.Models;
using System;
using System.Threading.Tasks;

namespace KoreNet.API.Services
{
    public interface IAtomicSettlementService
    {
        Task<AtomicSettlementResult> ExecuteFedNowSettlementAsync(FedNowSettlementRequest request);
        Task<AtomicSettlementResult> ExecuteRippleNetSettlementAsync(RippleNetSettlementRequest request);
        Task<AtomicSettlementResult> ExecuteCBDCRailsSettlementAsync(CBDCSettlementRequest request);
        Task<AtomicSettlementResult> ExecuteAtomicSettlementAsync(string settlementId, decimal obligeeAmount, decimal lenderAmount);
    }

    public class AtomicSettlementService : IAtomicSettlementService
    {
        private readonly ILogger<AtomicSettlementService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IKoreIdService _koreIdService;

        public AtomicSettlementService(
            ILogger<AtomicSettlementService> logger, 
            IAuditTrail auditTrail,
            IKoreIdService koreIdService)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _koreIdService = koreIdService;
        }

        public async Task<AtomicSettlementResult> ExecuteFedNowSettlementAsync(FedNowSettlementRequest request)
        {
            var transactionId = _koreIdService.GenerateKoreId(KoreIdType.Transaction);
            
            await _auditTrail.LogAsync("FedNowSettlementInitiated", new 
            { 
                transactionId,
                settlementId = request.SettlementId,
                amount = request.Amount,
                fromAccount = request.FromAccount,
                toAccount = request.ToAccount,
                currency = request.Currency
            });

            _logger.LogInformation("Executing FedNow settlement {SettlementId} with transaction ID {TransactionId}", 
                request.SettlementId, transactionId);

            await Task.Delay(100);

            return new AtomicSettlementResult 
            { 
                Success = true, 
                TransactionId = transactionId,
                Status = "FEDNOW_SETTLED"
            };
        }

        public async Task<AtomicSettlementResult> ExecuteRippleNetSettlementAsync(RippleNetSettlementRequest request)
        {
            var transactionId = _koreIdService.GenerateKoreId(KoreIdType.Transaction);
            
            await _auditTrail.LogAsync("RippleNetSettlementInitiated", new 
            { 
                transactionId,
                settlementId = request.SettlementId,
                amount = request.Amount,
                sourceCurrency = request.SourceCurrency,
                targetCurrency = request.TargetCurrency,
                corridorId = request.CorridorId
            });

            _logger.LogInformation("Executing RippleNet settlement {SettlementId} with transaction ID {TransactionId}", 
                request.SettlementId, transactionId);

            await Task.Delay(150);

            return new AtomicSettlementResult 
            { 
                Success = true, 
                TransactionId = transactionId,
                Status = "RIPPLENET_SETTLED" 
            };
        }

        public async Task<AtomicSettlementResult> ExecuteCBDCRailsSettlementAsync(CBDCSettlementRequest request)
        {
            var transactionId = _koreIdService.GenerateKoreId(KoreIdType.Transaction);
            
            await _auditTrail.LogAsync("CBDCRailsSettlementInitiated", new 
            { 
                transactionId,
                settlementId = request.SettlementId,
                amount = request.Amount,
                cbdcType = request.CBDCType,
                fromWallet = request.FromWallet,
                toWallet = request.ToWallet
            });

            _logger.LogInformation("Executing CBDC Rails settlement {SettlementId} with transaction ID {TransactionId}", 
                request.SettlementId, transactionId);

            await Task.Delay(50);

            return new AtomicSettlementResult 
            { 
                Success = true, 
                TransactionId = transactionId,
                Status = "CBDC_SETTLED" 
            };
        }

        public async Task<AtomicSettlementResult> ExecuteAtomicSettlementAsync(string settlementId, decimal obligeeAmount, decimal lenderAmount)
        {
            var transactionId = _koreIdService.GenerateKoreId(KoreIdType.Transaction);
            
            await _auditTrail.LogAsync("AtomicSettlementExecution", new 
            { 
                transactionId,
                settlementId,
                obligeeAmount,
                lenderAmount,
                totalAmount = obligeeAmount + lenderAmount
            });

            _logger.LogInformation("Executing atomic settlement {SettlementId} - Obligee: ${ObligeeAmount}M, Lender: ${LenderAmount}M", 
                settlementId, obligeeAmount / 1_000_000, lenderAmount / 1_000_000);

            await Task.Delay(200);

            return new AtomicSettlementResult 
            { 
                Success = true, 
                TransactionId = transactionId,
                Status = "ATOMIC_SETTLED" 
            };
        }
    }
}
