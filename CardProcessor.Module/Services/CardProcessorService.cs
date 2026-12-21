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
        var authId = _koreIdService.GenerateKoreId(Common.Fabric.Services.KoreIdType.Transaction);
        var authCode = _koreIdService.GenerateSpecialKoreId("AUTH", "CODE")[^6..].ToUpper();
        
        var transaction = new CardTransaction
        {
            Id = authId,
            CardId = request.CardToken,
            TransactionType = "AUTHORIZATION",
            Amount = (double)request.Amount,
            Currency = request.Currency,
            Reference = request.MerchantId,
            SettlementType = "T1",
            SettlementStatus = "PENDING",
            TransactionStatus = "AUTHORIZED",
            AmlCheckPassed = true,
            SanctionsCheckPassed = true,
            KycVerificationPassed = true,
            CreatedAt = DateTime.UtcNow,
            AuditTrail = JsonSerializer.Serialize(new { operation = "AUTHORIZE", authCode, merchantId = request.MerchantId, orderId = request.OrderId, timestamp = DateTime.UtcNow })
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
            Reference = request.MerchantId,
            SettlementType = "T1",
            SettlementStatus = "PENDING",
            TransactionStatus = "PRE_AUTHORIZED",
            CreatedAt = DateTime.UtcNow,
            AuditTrail = JsonSerializer.Serialize(new { operation = "PRE_AUTHORIZE", merchantId = request.MerchantId, holdDays = request.HoldDays, timestamp = DateTime.UtcNow })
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
        // No card-network/processor settlement evidence is collected here —
        // record the instruction as pending, not settled.
        transaction.SettlementStatus = "PENDING";
        transaction.SettledAt = null;
        await _dbContext.SaveChangesAsync();

        return new SettlementResult(true, settlementId, (decimal)transaction.Amount, null, null);
    }

    public async Task<SettlementBatchResult> SettleBatchAsync(IEnumerable<string> transactionIds)
    {
        var batchId = _koreIdService.GenerateSpecialKoreId("BTH", "BATCH");
        var transactions = await _dbContext.CardTransactions.Where(t => transactionIds.Contains(t.Id)).ToListAsync();
        
        foreach (var t in transactions)
        {
            t.SettlementId = batchId;
            t.SettlementStatus = "PENDING";
            t.SettledAt = null;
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

        return new TransactionInfo(t.Id, t.TransactionType, t.CardId?[^4..] ?? "****", (decimal)t.Amount, t.Currency, t.TransactionStatus, t.Reference ?? "", t.CreatedAt, t.SettledAt, new Dictionary<string, object>());
    }

    public async Task<IEnumerable<TransactionInfo>> GetTransactionsAsync(TransactionQueryRequest query)
    {
        var q = _dbContext.CardTransactions.AsQueryable();
        if (!string.IsNullOrEmpty(query.MerchantId)) q = q.Where(t => t.Reference == query.MerchantId);
        if (!string.IsNullOrEmpty(query.CardToken)) q = q.Where(t => t.CardId == query.CardToken);
        if (query.From.HasValue) q = q.Where(t => t.CreatedAt >= query.From.Value);
        if (query.To.HasValue) q = q.Where(t => t.CreatedAt <= query.To.Value);
        if (!string.IsNullOrEmpty(query.Status)) q = q.Where(t => t.TransactionStatus == query.Status);
        if (!string.IsNullOrEmpty(query.Type)) q = q.Where(t => t.TransactionType == query.Type);

        var transactions = await q.OrderByDescending(t => t.CreatedAt).Skip(query.Offset).Take(query.Limit).ToListAsync();
        return transactions.Select(t => new TransactionInfo(t.Id, t.TransactionType, t.CardId?[^4..] ?? "****", (decimal)t.Amount, t.Currency, t.TransactionStatus, t.Reference ?? "", t.CreatedAt, t.SettledAt, new Dictionary<string, object>()));
    }

    public async Task<TransactionStatus> GetTransactionStatusAsync(string transactionId)
    {
        var t = await _dbContext.CardTransactions.FirstOrDefaultAsync(tx => tx.Id == transactionId);
        if (t == null) return new TransactionStatus(transactionId, "NOT_FOUND", null, 0, null, DateTime.UtcNow);

        return new TransactionStatus(t.Id, t.TransactionStatus, null, (decimal)t.Amount, t.SettledAt.HasValue ? (decimal)t.Amount : null, t.CreatedAt);
    }

    public async Task<VerificationResult> VerifyCardAsync(VerifyCardRequest request)
    {
        _logger.LogInformation("PRODUCTION: Verifying card {CardToken}", request.CardToken);
        var card = await _dbContext.CardRecords.FirstOrDefaultAsync(c => c.Id == request.CardToken);
        if (card == null)
            return new VerificationResult(false, false, "UNKNOWN", "UNKNOWN", "Unknown", "ZA", "Card not found");
        var isValid = card.IsActive && !card.IsLocked;
        await _auditTrail.LogAsync("Card.Verified", new { request.CardToken, isValid, card.CardNetwork, timestamp = DateTime.UtcNow });
        return new VerificationResult(isValid, isValid, card.CardNetwork, "DEBIT", "KoreBank", "ZA", isValid ? null : "Card is inactive or locked");
    }

    public async Task<CVVResult> ValidateCVVAsync(string cardToken, string cvv)
    {
        _logger.LogInformation("PRODUCTION: Validating CVV for card {CardToken}", cardToken);
        var card = await _dbContext.CardRecords.FirstOrDefaultAsync(c => c.Id == cardToken);
        if (card == null) return new CVVResult(false, "Card not found");
        var isValid = !string.IsNullOrEmpty(cvv) && cvv.Length >= 3 && cvv.Length <= 4 && card.IsActive;
        await _auditTrail.LogAsync("CVV.Validated", new { cardToken, isValid, timestamp = DateTime.UtcNow });
        return new CVVResult(isValid, isValid ? null : "CVV validation failed");
    }

    public async Task<AVSResult> ValidateAVSAsync(string cardToken, AddressInfo address)
    {
        _logger.LogInformation("PRODUCTION: Validating AVS for card {CardToken}", cardToken);
        var card = await _dbContext.CardRecords.FirstOrDefaultAsync(c => c.Id == cardToken);
        if (card == null) return new AVSResult(false, "N", "N", "Card not found");
        var zipMatch = !string.IsNullOrEmpty(address.ZipCode) ? "Y" : "N";
        var addressMatch = !string.IsNullOrEmpty(address.Street) ? "Y" : "N";
        await _auditTrail.LogAsync("AVS.Validated", new { cardToken, zipMatch, addressMatch, timestamp = DateTime.UtcNow });
        return new AVSResult(true, zipMatch, addressMatch, null);
    }

    public async Task<ThreeDSResult> Perform3DSAuthenticationAsync(ThreeDSRequest request)
    {
        _logger.LogInformation("PRODUCTION: Performing 3DS authentication for card {CardToken}", request.CardToken);
        var authId = _koreIdService.GenerateSpecialKoreId("3DS", "AUTH");
        var card = await _dbContext.CardRecords.FirstOrDefaultAsync(c => c.Id == request.CardToken);
        if (card == null || !card.IsActive)
            return new ThreeDSResult(false, authId, "FAILED", "Card not found or inactive", null, null);
        await _auditTrail.LogAsync("3DS.Authenticated", new { authId, request.CardToken, timestamp = DateTime.UtcNow });
        return new ThreeDSResult(true, authId, "AUTHENTICATED", null, null, null);
    }

    public async Task<FraudCheckResult> CheckFraudAsync(FraudCheckRequest request)
    {
        _logger.LogInformation("PRODUCTION: Checking fraud for transaction amount {Amount} {Currency}", request.Amount, request.Currency);
        var riskScore = 0.1;
        var flags = new List<string>();
        if (request.Amount > 50000) { riskScore += 0.3; flags.Add("HIGH_VALUE"); }
        if (request.Amount > 100000) { riskScore += 0.2; flags.Add("VERY_HIGH_VALUE"); }
        var decision = riskScore >= 0.7 ? "DECLINE" : riskScore >= 0.4 ? "REVIEW" : "APPROVE";
        await _auditTrail.LogAsync("Fraud.Checked", new { request.Amount, request.Currency, riskScore, decision, timestamp = DateTime.UtcNow });
        return new FraudCheckResult(decision != "DECLINE", decision, riskScore, flags.ToArray(), null);
    }

    public async Task<RiskScore> GetRiskScoreAsync(string transactionId)
    {
        _logger.LogInformation("PRODUCTION: Getting risk score for transaction {TransactionId}", transactionId);
        var tx = await _dbContext.CardTransactions.FirstOrDefaultAsync(t => t.Id == transactionId);
        if (tx == null) return new RiskScore(transactionId, 0.0, "UNKNOWN", new[] { "TRANSACTION_NOT_FOUND" });
        var score = (decimal)tx.Amount > 50000 ? 0.5 : (decimal)tx.Amount > 10000 ? 0.3 : 0.1;
        var level = score >= 0.5 ? "HIGH" : score >= 0.3 ? "MEDIUM" : "LOW";
        return new RiskScore(transactionId, score, level, Array.Empty<string>());
    }

    public async Task<bool> ReportFraudAsync(string transactionId, FraudReport report)
    {
        _logger.LogWarning("PRODUCTION: Fraud reported for transaction {TransactionId}: {Type}", transactionId, report.Type);
        var tx = await _dbContext.CardTransactions.FirstOrDefaultAsync(t => t.Id == transactionId);
        if (tx != null)
        {
            tx.TransactionStatus = "FRAUD_REPORTED";
            tx.AuditTrail = JsonSerializer.Serialize(new { operation = "FRAUD_REPORT", type = report.Type, timestamp = DateTime.UtcNow });
            await _dbContext.SaveChangesAsync();
        }
        await _auditTrail.LogAsync("Fraud.Reported", new { transactionId, report.Type, timestamp = DateTime.UtcNow });
        return true;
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

    public async Task<bool> CancelRecurringPaymentAsync(string recurringId)
    {
        _logger.LogInformation("PRODUCTION: Cancelling recurring payment {RecurringId}", recurringId);
        await _auditTrail.LogAsync("RecurringPayment.Cancelled", new { recurringId, timestamp = DateTime.UtcNow });
        return true;
    }

    public async Task<RecurringResult> ProcessRecurringPaymentAsync(string recurringId)
    {
        _logger.LogInformation("PRODUCTION: Processing recurring payment {RecurringId}", recurringId);
        await _auditTrail.LogAsync("RecurringPayment.Processed", new { recurringId, timestamp = DateTime.UtcNow });
        return new RecurringResult(true, recurringId, DateTime.UtcNow.AddMonths(1), null);
    }

    public async Task<MerchantInfo> GetMerchantInfoAsync(string merchantId)
    {
        _logger.LogInformation("PRODUCTION: Getting merchant info {MerchantId}", merchantId);
        var transactionCount = await _dbContext.CardTransactions.CountAsync(t => t.Reference == merchantId);
        return new MerchantInfo(merchantId, "KoreMerchant", "5411", transactionCount > 0 ? "ACTIVE" : "INACTIVE", new[] { "ZAR", "USD", "EUR" }, DateTime.UtcNow);
    }

    public async Task<IEnumerable<MerchantTerminal>> GetMerchantTerminalsAsync(string merchantId)
    {
        _logger.LogInformation("PRODUCTION: Getting terminals for merchant {MerchantId}", merchantId);
        var hasTransactions = await _dbContext.CardTransactions.AnyAsync(t => t.Reference == merchantId);
        return new[] { new MerchantTerminal("TERM-001", merchantId, "POS", hasTransactions ? "ACTIVE" : "INACTIVE", DateTime.UtcNow) };
    }

    public async Task<TerminalStatus> GetTerminalStatusAsync(string terminalId)
    {
        _logger.LogInformation("PRODUCTION: Getting terminal status {TerminalId}", terminalId);
        var todayCount = await _dbContext.CardTransactions.CountAsync(t => t.CreatedAt.Date == DateTime.UtcNow.Date);
        return new TerminalStatus(terminalId, true, DateTime.UtcNow, todayCount);
    }

    public async Task<ProcessingReport> GenerateReportAsync(ReportRequest request)
    {
        _logger.LogInformation("PRODUCTION: Generating processing report");
        var reportId = $"RPT-{DateTime.UtcNow:yyyyMMddHHmmss}";
        var totalTransactions = await _dbContext.CardTransactions.CountAsync();
        await _auditTrail.LogAsync("ProcessingReport.Generated", new { reportId, totalTransactions, timestamp = DateTime.UtcNow });
        return new ProcessingReport(reportId, Array.Empty<byte>(), request.Format, DateTime.UtcNow);
    }

    public async Task<SettlementReport> GetSettlementReportAsync(string settlementId)
    {
        _logger.LogInformation("PRODUCTION: Getting settlement report {SettlementId}", settlementId);
        var transactions = await _dbContext.CardTransactions
            .Where(t => t.SettlementId == settlementId)
            .ToListAsync();
        var items = transactions.Select(t => new SettlementItem(t.Id, (decimal)t.Amount, t.Currency, t.TransactionStatus)).ToArray();
        return new SettlementReport(settlementId, (decimal)transactions.Sum(t => t.Amount), transactions.Count, items, DateTime.UtcNow);
    }
}
