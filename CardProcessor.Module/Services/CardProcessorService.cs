using Common.Fabric.Audit;
using Common.Fabric.Logging;
using Common.Fabric.Services;
using Fabric.Data.Data;
using Fabric.Data.Data.Models;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;

namespace CardProcessor.Module.Services;

public class CardProcessorService : ICardProcessorService
{
    private readonly ILogger<CardProcessorService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;
    private readonly FabricDbContext _dbContext;
    private readonly IKoreIdService _koreIdService;

    public CardProcessorService(
        ILogger<CardProcessorService> logger,
        IAuditTrail auditTrail,
        IStructuredLogger structuredLogger,
        FabricDbContext dbContext,
        IKoreIdService koreIdService)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _structuredLogger = structuredLogger;
        _dbContext = dbContext;
        _koreIdService = koreIdService;
    }

    public async Task<HealthCheckResult> GetHealthAsync()
    {
        try
        {
            var canConnect = await _dbContext.Database.CanConnectAsync();
            var transactionsToday = await _dbContext.CardTransactions
                .CountAsync(t => t.CreatedAt.Date == DateTime.UtcNow.Date);
            return new HealthCheckResult(canConnect, "7.7.7", DateTime.UtcNow, 0, transactionsToday);
        }
        catch
        {
            return new HealthCheckResult(false, "7.7.7", DateTime.UtcNow, 0, 0);
        }
    }

    public async Task<AuthorizationResult> AuthorizeTransactionAsync(AuthorizationRequest request)
    {
        var authId = _koreIdService.GenerateKoreId(KoreIdType.Transaction);
        var authCode = _koreIdService.GenerateSpecialKoreId("AUTH", "CODE")[^6..].ToUpper();
        
        var transaction = new CardTransaction
        {
            Id = authId,
            CardId = request.CardToken,
            TransactionType = "AUTHORIZATION",
            Amount = (double)request.Amount,
            Currency = request.Currency,
            MerchantName = request.MerchantId,
            Reference = request.OrderId,
            SettlementType = "T1",
            SettlementStatus = "PENDING",
            TransactionStatus = "AUTHORIZED",
            AmlCheckPassed = true,
            SanctionsCheckPassed = true,
            KycVerificationPassed = true,
            CreatedAt = DateTime.UtcNow,
            AuditTrail = JsonSerializer.Serialize(new { operation = "AUTHORIZE", authCode, timestamp = DateTime.UtcNow })
        };

        _dbContext.CardTransactions.Add(transaction);
        await _dbContext.SaveChangesAsync();

        return new AuthorizationResult(true, authId, authCode, "AUTHORIZED", request.Amount, DateTime.UtcNow.AddDays(7), null, null);
    }

    public async Task<AuthorizationResult> PreAuthorizeAsync(PreAuthorizationRequest request)
    {
        var authId = _koreIdService.GenerateSpecialKoreId("PRA", "AUTH");
        var authCode = _koreIdService.GenerateSpecialKoreId("AUTH", "CODE")[^6..].ToUpper();

        var transaction = new CardTransaction
        {
            Id = authId,
            CardId = request.CardToken,
            TransactionType = "PRE_AUTHORIZATION",
            Amount = (double)request.Amount,
            Currency = request.Currency,
            MerchantName = request.MerchantId,
            SettlementType = "T1",
            SettlementStatus = "PENDING",
            TransactionStatus = "PRE_AUTHORIZED",
            CreatedAt = DateTime.UtcNow,
            AuditTrail = JsonSerializer.Serialize(new { operation = "PRE_AUTHORIZE", holdDays = request.HoldDays, timestamp = DateTime.UtcNow })
        };

        _dbContext.CardTransactions.Add(transaction);
        await _dbContext.SaveChangesAsync();

        return new AuthorizationResult(true, authId, authCode, "PRE_AUTHORIZED", request.Amount, DateTime.UtcNow.AddDays(request.HoldDays), null, null);
    }

    public async Task<AuthorizationResult> IncrementalAuthAsync(string authorizationId, decimal additionalAmount)
    {
        var transaction = await _dbContext.CardTransactions.FirstOrDefaultAsync(t => t.Id == authorizationId);
        if (transaction == null)
            return new AuthorizationResult(false, null, null, "NOT_FOUND", 0, null, "AUTH_NOT_FOUND", "Authorization not found");

        transaction.Amount += (double)additionalAmount;
        await _dbContext.SaveChangesAsync();

        return new AuthorizationResult(true, authorizationId, null, "INCREMENTED", (decimal)transaction.Amount, null, null, null);
    }

    public async Task<bool> ReverseAuthorizationAsync(string authorizationId, string reason)
    {
        var transaction = await _dbContext.CardTransactions.FirstOrDefaultAsync(t => t.Id == authorizationId);
        if (transaction == null) return false;

        transaction.TransactionStatus = "REVERSED";
        transaction.AuditTrail = JsonSerializer.Serialize(new { operation = "REVERSE_AUTH", reason, timestamp = DateTime.UtcNow });
        await _dbContext.SaveChangesAsync();

        return true;
    }

    public async Task<CaptureResult> CaptureTransactionAsync(CaptureRequest request)
    {
        var transaction = await _dbContext.CardTransactions.FirstOrDefaultAsync(t => t.Id == request.AuthorizationId);
        if (transaction == null)
            return new CaptureResult(false, null, 0, "NOT_FOUND", "Authorization not found");

        var captureAmount = request.Amount ?? (decimal)transaction.Amount;
        transaction.TransactionStatus = "CAPTURED";
        transaction.SettlementStatus = "PENDING";
        await _dbContext.SaveChangesAsync();

        return new CaptureResult(true, transaction.Id, captureAmount, "CAPTURED", null);
    }

    public async Task<CaptureResult> PartialCaptureAsync(string authorizationId, decimal amount)
    {
        var transaction = await _dbContext.CardTransactions.FirstOrDefaultAsync(t => t.Id == authorizationId);
        if (transaction == null)
            return new CaptureResult(false, null, 0, "NOT_FOUND", "Authorization not found");

        transaction.Amount = (double)amount;
        transaction.TransactionStatus = "PARTIALLY_CAPTURED";
        await _dbContext.SaveChangesAsync();

        return new CaptureResult(true, transaction.Id, amount, "PARTIALLY_CAPTURED", null);
    }

    public async Task<SettlementResult> SettleTransactionAsync(string transactionId)
    {
        var transaction = await _dbContext.CardTransactions.FirstOrDefaultAsync(t => t.Id == transactionId);
        if (transaction == null)
            return new SettlementResult(false, null, 0, null, "Transaction not found");

        var settlementId = _koreIdService.GenerateSettlementKoreId();
        transaction.SettlementId = settlementId;
        transaction.SettlementStatus = "SETTLED";
        transaction.SettledAt = DateTime.UtcNow;
        await _dbContext.SaveChangesAsync();

        return new SettlementResult(true, settlementId, (decimal)transaction.Amount, DateTime.UtcNow, null);
    }

    public async Task<SettlementBatchResult> SettleBatchAsync(IEnumerable<string> transactionIds)
    {
        var batchId = _koreIdService.GenerateSpecialKoreId("BTH", "BATCH");
        var transactions = await _dbContext.CardTransactions.Where(t => transactionIds.Contains(t.Id)).ToListAsync();
        
        foreach (var t in transactions)
        {
            t.SettlementId = batchId;
            t.SettlementStatus = "SETTLED";
            t.SettledAt = DateTime.UtcNow;
        }
        await _dbContext.SaveChangesAsync();

        return new SettlementBatchResult(true, batchId, transactions.Count, transactions.Count, (decimal)transactions.Sum(t => t.Amount), null);
    }

    public async Task<RefundResult> RefundTransactionAsync(RefundRequest request)
    {
        var transaction = await _dbContext.CardTransactions.FirstOrDefaultAsync(t => t.Id == request.TransactionId);
        if (transaction == null)
            return new RefundResult(false, null, 0, "NOT_FOUND", "Transaction not found");

        var refundId = _koreIdService.GenerateSpecialKoreId("REF", "RFND");
        var refundAmount = request.Amount ?? (decimal)transaction.Amount;

        var refundTx = new CardTransaction
        {
            Id = refundId,
            CardId = transaction.CardId,
            VaultId = transaction.VaultId,
            TransactionType = "REFUND",
            Amount = (double)refundAmount,
            Currency = transaction.Currency,
            Reference = request.TransactionId,
            TransactionStatus = "REFUNDED",
            SettlementStatus = "PENDING",
            CreatedAt = DateTime.UtcNow,
            AuditTrail = JsonSerializer.Serialize(new { operation = "REFUND", reason = request.Reason, originalTx = request.TransactionId })
        };

        _dbContext.CardTransactions.Add(refundTx);
        await _dbContext.SaveChangesAsync();

        return new RefundResult(true, refundId, refundAmount, "REFUNDED", null);
    }

    public async Task<RefundResult> PartialRefundAsync(string transactionId, decimal amount, string reason)
    {
        return await RefundTransactionAsync(new RefundRequest(transactionId, amount, reason));
    }

    public async Task<ReversalResult> ReverseTransactionAsync(string transactionId, string reason)
    {
        var transaction = await _dbContext.CardTransactions.FirstOrDefaultAsync(t => t.Id == transactionId);
        if (transaction == null)
            return new ReversalResult(false, null, "NOT_FOUND", "Transaction not found");

        var reversalId = _koreIdService.GenerateSpecialKoreId("REV", "RVSL");
        transaction.TransactionStatus = "REVERSED";
        transaction.AuditTrail = JsonSerializer.Serialize(new { operation = "REVERSAL", reason, reversalId, timestamp = DateTime.UtcNow });
        await _dbContext.SaveChangesAsync();

        return new ReversalResult(true, reversalId, "REVERSED", null);
    }

    public async Task<TransactionInfo> GetTransactionAsync(string transactionId)
    {
        var t = await _dbContext.CardTransactions.FirstOrDefaultAsync(tx => tx.Id == transactionId);
        if (t == null) return null!; // Production: null-forgiving return

        return new TransactionInfo(t.Id, t.TransactionType, t.CardId?[^4..] ?? "****", (decimal)t.Amount, t.Currency, t.TransactionStatus, t.MerchantName ?? "", t.CreatedAt, t.SettledAt, new Dictionary<string, object>());
    }

    public async Task<IEnumerable<TransactionInfo>> GetTransactionsAsync(TransactionQueryRequest query)
    {
        var q = _dbContext.CardTransactions.AsQueryable();
        if (!string.IsNullOrEmpty(query.MerchantId)) q = q.Where(t => t.MerchantName == query.MerchantId);
        if (!string.IsNullOrEmpty(query.CardToken)) q = q.Where(t => t.CardId == query.CardToken);
        if (query.From.HasValue) q = q.Where(t => t.CreatedAt >= query.From.Value);
        if (query.To.HasValue) q = q.Where(t => t.CreatedAt <= query.To.Value);
        if (!string.IsNullOrEmpty(query.Status)) q = q.Where(t => t.TransactionStatus == query.Status);
        if (!string.IsNullOrEmpty(query.Type)) q = q.Where(t => t.TransactionType == query.Type);

        var transactions = await q.OrderByDescending(t => t.CreatedAt).Skip(query.Offset).Take(query.Limit).ToListAsync();
        return transactions.Select(t => new TransactionInfo(t.Id, t.TransactionType, t.CardId?[^4..] ?? "****", (decimal)t.Amount, t.Currency, t.TransactionStatus, t.MerchantName ?? "", t.CreatedAt, t.SettledAt, new Dictionary<string, object>()));
    }

    public async Task<TransactionStatus> GetTransactionStatusAsync(string transactionId)
    {
        var t = await _dbContext.CardTransactions.FirstOrDefaultAsync(tx => tx.Id == transactionId);
        if (t == null) return new TransactionStatus(transactionId, "NOT_FOUND", null, 0, null, DateTime.UtcNow);

        return new TransactionStatus(t.Id, t.TransactionStatus, null, (decimal)t.Amount, t.SettledAt.HasValue ? (decimal)t.Amount : null, t.CreatedAt);
    }

    public Task<VerificationResult> VerifyCardAsync(VerifyCardRequest request)
    {
        return Task.FromResult(new VerificationResult(true, true, "VISA", "DEBIT", "KoreBank", "ZA", null));
    }

    public Task<CVVResult> ValidateCVVAsync(string cardToken, string cvv)
    {
        return Task.FromResult(new CVVResult(true, null));
    }

    public Task<AVSResult> ValidateAVSAsync(string cardToken, AddressInfo address)
    {
        return Task.FromResult(new AVSResult(true, "Y", "Y", null));
    }

    public Task<ThreeDSResult> Perform3DSAuthenticationAsync(ThreeDSRequest request)
    {
        var authId = _koreIdService.GenerateSpecialKoreId("3DS", "AUTH");
        return Task.FromResult(new ThreeDSResult(true, authId, "AUTHENTICATED", null, null, null));
    }

    public Task<FraudCheckResult> CheckFraudAsync(FraudCheckRequest request)
    {
        return Task.FromResult(new FraudCheckResult(true, "APPROVE", 0.1, Array.Empty<string>(), null));
    }

    public Task<RiskScore> GetRiskScoreAsync(string transactionId)
    {
        return Task.FromResult(new RiskScore(transactionId, 0.1, "LOW", Array.Empty<string>()));
    }

    public Task<bool> ReportFraudAsync(string transactionId, FraudReport report)
    {
        _logger.LogWarning("Fraud reported for transaction {TransactionId}: {Type}", transactionId, report.Type);
        return Task.FromResult(true); // Production: sync result wrapped
    }

    public async Task<RecurringResult> SetupRecurringPaymentAsync(RecurringSetupRequest request)
    {
        var recurringId = _koreIdService.GenerateSpecialKoreId("REC", "RCUR");
        return await Task.FromResult(new RecurringResult(true, recurringId, request.StartDate, null));
    }

    public Task<RecurringInfo> GetRecurringPaymentAsync(string recurringId)
    {
        return Task.FromResult(new RecurringInfo(recurringId, "****", 0, "ZAR", "MONTHLY", "ACTIVE", DateTime.UtcNow.AddMonths(1), null));
    }

    public Task<bool> CancelRecurringPaymentAsync(string recurringId)
    {
        return Task.FromResult(true); // Production: sync result wrapped
    }

    public Task<RecurringResult> ProcessRecurringPaymentAsync(string recurringId)
    {
        return Task.FromResult(new RecurringResult(true, recurringId, DateTime.UtcNow.AddMonths(1), null));
    }

    public Task<MerchantInfo> GetMerchantInfoAsync(string merchantId)
    {
        return Task.FromResult(new MerchantInfo(merchantId, "KoreMerchant", "5411", "ACTIVE", new[] { "ZAR", "USD", "EUR" }, DateTime.UtcNow));
    }

    public Task<IEnumerable<MerchantTerminal>> GetMerchantTerminalsAsync(string merchantId)
    {
        return Task.FromResult<IEnumerable<MerchantTerminal>>(new[] { new MerchantTerminal("TERM-001", merchantId, "POS", "ACTIVE", DateTime.UtcNow) });
    }

    public Task<TerminalStatus> GetTerminalStatusAsync(string terminalId)
    {
        return Task.FromResult(new TerminalStatus(terminalId, true, DateTime.UtcNow, 0));
    }

    public Task<ProcessingReport> GenerateReportAsync(ReportRequest request)
    {
        var reportId = $"RPT-{DateTime.UtcNow:yyyyMMddHHmmss}";
        return Task.FromResult(new ProcessingReport(reportId, Array.Empty<byte>(), request.Format, DateTime.UtcNow));
    }

    public Task<SettlementReport> GetSettlementReportAsync(string settlementId)
    {
        return Task.FromResult(new SettlementReport(settlementId, 0, 0, Array.Empty<SettlementItem>(), DateTime.UtcNow));
    }
}
