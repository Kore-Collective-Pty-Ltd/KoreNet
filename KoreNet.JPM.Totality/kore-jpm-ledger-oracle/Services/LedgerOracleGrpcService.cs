using System.Threading.Tasks;
using Grpc.Core;
using Microsoft.Extensions.Logging;
using KoreNet.JPM.LedgerOracle.Models;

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

        public async Task<GrpcLedgerEntryResponse> GetLedgerEntries(GrpcLedgerEntryRequest request, ServerCallContext context)
        {
            _logger.LogInformation("gRPC GetLedgerEntries called for {TransactionId}", request.TransactionId);
            
            var entries = await _ledgerService.GetEntriesByTransactionAsync(request.TransactionId, context.CancellationToken);
            
            return new GrpcLedgerEntryResponse
            {
                Success = entries != null && entries.Count > 0,
                TransactionId = request.TransactionId,
                EntryCount = entries?.Count ?? 0
            };
        }

        public async Task<GrpcAPOStateResponse> GetAPOState(GrpcAPOStateRequest request, ServerCallContext context)
        {
            _logger.LogInformation("gRPC GetAPOState called for {TransactionId}", request.TransactionId);
            
            var state = await _apoStateService.GetAPOStateAsync(request.TransactionId, context.CancellationToken);
            
            return new GrpcAPOStateResponse
            {
                Success = state.Success,
                TransactionId = request.TransactionId,
                CurrentState = state.CurrentState.ToString()
            };
        }

        public async Task<GrpcReconcileResponse> ReconcileTransaction(GrpcReconcileRequest request, ServerCallContext context)
        {
            _logger.LogInformation("gRPC ReconcileTransaction called for {TransactionId}", request.TransactionId);
            
            var result = await _reconciliationService.ReconcileTransactionAsync(request.TransactionId, context.CancellationToken);
            
            return new GrpcReconcileResponse
            {
                Success = result.Status == "RECONCILED",
                ReconciliationId = result.ReconciliationId,
                Status = result.Status
            };
        }

        public async Task<GrpcSyncResponse> SyncLedger(GrpcSyncRequest request, ServerCallContext context)
        {
            _logger.LogInformation("gRPC SyncLedger called for {LedgerId}", request.LedgerId);
            
            var result = await _syncService.SyncLedgerAsync(request.LedgerId, context.CancellationToken);
            
            return new GrpcSyncResponse
            {
                Success = result.Success,
                SyncId = result.SyncId,
                Status = result.Status
            };
        }

        public async Task<GrpcBalanceResponse> GetBalance(GrpcBalanceRequest request, ServerCallContext context)
        {
            _logger.LogInformation("gRPC GetBalance called for {AccountId} {Currency}", request.AccountId, request.Currency);
            
            var result = await _ledgerService.GetBalanceAsync(request.AccountId, request.Currency, context.CancellationToken);
            
            return new GrpcBalanceResponse
            {
                Success = result.Success,
                AccountId = result.AccountId,
                Currency = result.Currency,
                AvailableBalance = result.Balance?.AvailableBalance ?? 0m,
                TotalBalance = result.Balance?.TotalBalance ?? 0m
            };
        }
    }

    // gRPC Request/Response DTOs (prefixed with Grpc to avoid conflicts with Models)
    public class GrpcLedgerEntryRequest { public string TransactionId { get; set; } = string.Empty; }
    public class GrpcLedgerEntryResponse { public bool Success { get; set; } public string TransactionId { get; set; } = string.Empty; public int EntryCount { get; set; } }
    
    public class GrpcAPOStateRequest { public string TransactionId { get; set; } = string.Empty; }
    public class GrpcAPOStateResponse { public bool Success { get; set; } public string TransactionId { get; set; } = string.Empty; public string CurrentState { get; set; } = string.Empty; }
    
    public class GrpcReconcileRequest { public string TransactionId { get; set; } = string.Empty; }
    public class GrpcReconcileResponse { public bool Success { get; set; } public string ReconciliationId { get; set; } = string.Empty; public string Status { get; set; } = string.Empty; }
    
    public class GrpcSyncRequest { public string LedgerId { get; set; } = string.Empty; }
    public class GrpcSyncResponse { public bool Success { get; set; } public string SyncId { get; set; } = string.Empty; public string Status { get; set; } = string.Empty; }
    
    public class GrpcBalanceRequest { public string AccountId { get; set; } = string.Empty; public string Currency { get; set; } = string.Empty; }
    public class GrpcBalanceResponse { public bool Success { get; set; } public string AccountId { get; set; } = string.Empty; public string Currency { get; set; } = string.Empty; public decimal AvailableBalance { get; set; } public decimal TotalBalance { get; set; } }
}
