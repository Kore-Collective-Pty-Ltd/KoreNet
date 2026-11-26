using System.Linq;
using System.Threading.Tasks;
using Grpc.Core;
using Microsoft.Extensions.Logging;

namespace KoreNet.JPM.LedgerOracle.Services
{
    public class LedgerOracleGrpcService
    {
        private readonly ILedgerOracleService _ledgerService;
        private readonly IAPOStateService _apoStateService;
        private readonly IReconciliationService _reconciliationService;
        private readonly ILedgerSyncService _syncService;
        private readonly IBalanceService _balanceService;
        private readonly ILogger<LedgerOracleGrpcService> _logger;

        public LedgerOracleGrpcService(
            ILedgerOracleService ledgerService,
            IAPOStateService apoStateService,
            IReconciliationService reconciliationService,
            ILedgerSyncService syncService,
            IBalanceService balanceService,
            ILogger<LedgerOracleGrpcService> logger)
        {
            _ledgerService = ledgerService;
            _apoStateService = apoStateService;
            _reconciliationService = reconciliationService;
            _syncService = syncService;
            _balanceService = balanceService;
            _logger = logger;
        }

        public async Task<LedgerEntryResponse> GetLedgerEntry(GrpcLedgerEntryRequest request, ServerCallContext context)
        {
            _logger.LogInformation("gRPC GetLedgerEntry called for {TransactionId}", request.TransactionId);
            
            var entries = await _ledgerService.GetEntriesByTransactionAsync(request.TransactionId, context.CancellationToken);
            var entry = entries.FirstOrDefault();
            
            return new LedgerEntryResponse
            {
                Success = entry != null,
                TransactionId = request.TransactionId,
                Status = entry != null ? entry.Status.ToString() : "NOT_FOUND"
            };
        }

        public async Task<APOStateResponse> GetAPOState(APOStateRequest request, ServerCallContext context)
        {
            _logger.LogInformation("gRPC GetAPOState called for {TransactionId}", request.TransactionId);
            
            var state = await _apoStateService.GetAPOStateAsync(request.TransactionId, context.CancellationToken);
            
            return new APOStateResponse
            {
                Success = state != null,
                TransactionId = request.TransactionId,
                CurrentState = state != null ? state.CurrentState.ToString() : "UNKNOWN"
            };
        }

        public async Task<ReconcileResponse> ReconcileTransaction(ReconcileRequest request, ServerCallContext context)
        {
            _logger.LogInformation("gRPC ReconcileTransaction called for {TransactionId}", request.TransactionId);
            
            var result = await _reconciliationService.ReconcileTransactionAsync(request.TransactionId, context.CancellationToken);
            
            return new ReconcileResponse
            {
                Success = result.Status == "RECONCILED",
                ReconciliationId = result.ReconciliationId,
                Status = result.Status
            };
        }

        public async Task<SyncResponse> SyncLedger(SyncRequest request, ServerCallContext context)
        {
            _logger.LogInformation("gRPC SyncLedger called for {LedgerId}", request.LedgerId);
            
            var result = await _syncService.SyncLedgerAsync(request.LedgerId, context.CancellationToken);
            
            return new SyncResponse
            {
                Success = result.Success,
                SyncId = result.SyncId,
                Status = result.Status
            };
        }

        public async Task<BalanceResponse> GetBalance(BalanceRequest request, ServerCallContext context)
        {
            _logger.LogInformation("gRPC GetBalance called for {AccountId} {Currency}", request.AccountId, request.Currency);
            
            var balance = await _balanceService.GetBalanceAsync(request.AccountId, request.Currency, context.CancellationToken);
            
            return new BalanceResponse
            {
                Success = string.IsNullOrEmpty(balance.ErrorMessage),
                AccountId = balance.AccountId,
                Currency = balance.Currency,
                AvailableBalance = balance.AvailableBalance,
                CurrentBalance = balance.CurrentBalance
            };
        }
    }

    // Request/Response DTOs for gRPC
    public class GrpcLedgerEntryRequest { public string TransactionId { get; set; } = string.Empty; }
    public class LedgerEntryResponse { public bool Success { get; set; } public string TransactionId { get; set; } = string.Empty; public string Status { get; set; } = string.Empty; }
    
    public class APOStateRequest { public string TransactionId { get; set; } = string.Empty; }
    public class APOStateResponse { public bool Success { get; set; } public string TransactionId { get; set; } = string.Empty; public string CurrentState { get; set; } = string.Empty; }
    
    public class ReconcileRequest { public string TransactionId { get; set; } = string.Empty; }
    public class ReconcileResponse { public bool Success { get; set; } public string ReconciliationId { get; set; } = string.Empty; public string Status { get; set; } = string.Empty; }
    
    public class SyncRequest { public string LedgerId { get; set; } = string.Empty; }
    public class SyncResponse { public bool Success { get; set; } public string SyncId { get; set; } = string.Empty; public string Status { get; set; } = string.Empty; }
    
    public class BalanceRequest { public string AccountId { get; set; } = string.Empty; public string Currency { get; set; } = string.Empty; }
    public class BalanceResponse { public bool Success { get; set; } public string AccountId { get; set; } = string.Empty; public string Currency { get; set; } = string.Empty; public decimal AvailableBalance { get; set; } public decimal CurrentBalance { get; set; } }
}
