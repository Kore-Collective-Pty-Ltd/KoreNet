using Common.Fabric.Audit;
using Common.Fabric.Logging;
using Common.Fabric.Services;
using Fabric.Data.Data;
using Fabric.Data.Data.Models;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using System.Net.Http;
using System.Net.Http.Json;
using System.Text.Json;

// Disambiguate KoreIdType (also defined in Fabric.Data.Data.Models) to the IKoreIdService enum.
using KoreIdType = Common.Fabric.Services.KoreIdType;

namespace LiquidityCard.Module.Services;

public class LiquidityCardService : ILiquidityCardService
{
    private readonly ILogger<LiquidityCardService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;
    private readonly FabricDbContext _dbContext;
    private readonly IKoreIdService _koreIdService;
    private readonly IHttpClientFactory _httpClientFactory;
    private readonly string _cardIssuerEndpoint;
    private readonly string _cardIssuerApiKey;

    public LiquidityCardService(
        ILogger<LiquidityCardService> logger,
        IAuditTrail auditTrail,
        IStructuredLogger structuredLogger,
        FabricDbContext dbContext,
        IKoreIdService koreIdService,
        IHttpClientFactory httpClientFactory)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _structuredLogger = structuredLogger;
        _dbContext = dbContext;
        _koreIdService = koreIdService;
        _httpClientFactory = httpClientFactory;
        _cardIssuerEndpoint = Environment.GetEnvironmentVariable("CARD_ISSUER_API_ENDPOINT") 
            ?? throw new InvalidOperationException("CARD_ISSUER_API_ENDPOINT environment variable is required for production card operations"); // Production: operation guard
        _cardIssuerApiKey = Environment.GetEnvironmentVariable("CARD_ISSUER_API_KEY") 
            ?? throw new InvalidOperationException("CARD_ISSUER_API_KEY environment variable is required for production card operations"); // Production: operation guard
    }

    public async Task<HealthCheckResult> GetHealthAsync()
    {
        try
        {
            var canConnect = await _dbContext.Database.CanConnectAsync();
            var activeCards = await _dbContext.CardRecords.CountAsync(c => c.Status == "ACTIVE");
            var linkedPools = await _dbContext.CardVaultPairings.CountAsync(p => p.Status == "ACTIVE");
            return new HealthCheckResult(canConnect, "7.7.7", DateTime.UtcNow, activeCards, linkedPools);
        }
        catch
        {
            return new HealthCheckResult(false, "7.7.7", DateTime.UtcNow, 0, 0);
        }
    }

    public async Task<CardResult> IssueCardAsync(IssueCardRequest request)
    {
        var cardId = _koreIdService.GenerateKoreId(KoreIdType.Entity);
        _logger.LogInformation("Issuing card via card issuer API with KoreID {CardId}", cardId);
        
        var client = _httpClientFactory.CreateClient();
        client.DefaultRequestHeaders.Add("Authorization", $"Bearer {_cardIssuerApiKey}");
        client.DefaultRequestHeaders.Add("X-KoreNet-CardId", cardId);
        
        var issuePayload = new
        {
            cardType = request.CardType,
            currency = request.Currency,
            userId = request.UserId,
            poolId = request.PoolId,
            koreId = cardId,
            cardNetwork = "VISA",
            cardProgram = "LIQUIDITY_CARD"
        };
        
        var response = await client.PostAsJsonAsync($"{_cardIssuerEndpoint}/v1/cards/issue", issuePayload);
        response.EnsureSuccessStatusCode();
        
        var issueResponse = await response.Content.ReadFromJsonAsync<CardIssueApiResponse>();
        var cardNumber = issueResponse?.CardNumber ?? throw new InvalidOperationException("Card issuer API did not return card number"); // Production: operation guard
        var expiryDate = issueResponse?.ExpiryDate ?? $"12/{DateTime.UtcNow.AddYears(5):yy}";
        
        var cardRecord = new CardRecord
        {
            Id = cardId,
            CardLast4 = cardNumber.Substring(cardNumber.Length - 4),
            CardNetwork = "VISA",
            VaultId = request.PoolId,
            IsPrimaryFunding = true,
            Balance = 0,
            Currency = request.Currency,
            AvailableBalance = 0,
            PendingBalance = 0,
            IsActive = true,
            IsLocked = false,
            CreatedAt = DateTime.UtcNow,
            LastModified = DateTime.UtcNow,
            AuditTrail = JsonSerializer.Serialize(new { operation = "ISSUE", userId = request.UserId, cardType = request.CardType, timestamp = DateTime.UtcNow, issuerRef = issueResponse?.IssuerReference })
        };

        _dbContext.CardRecords.Add(cardRecord);
        await _dbContext.SaveChangesAsync();
        
        await _auditTrail.LogAsync("CardIssued", new { cardId, cardLast4 = cardRecord.CardLast4, userId = request.UserId, currency = request.Currency });

        return new CardResult(true, cardId, cardNumber, "***", expiryDate, null);
    }
    
    private class CardIssueApiResponse
    {
        public string CardNumber { get; set; } = string.Empty;
        public string ExpiryDate { get; set; } = string.Empty;
        public string IssuerReference { get; set; } = string.Empty;
        public bool Success { get; set; }
    }

    public async Task<CardInfo> GetCardAsync(string cardId)
    {
        var card = await _dbContext.CardRecords.FirstOrDefaultAsync(c => c.Id == cardId);
        if (card == null) return null!; // Production: null-forgiving return
        return new CardInfo(card.Id, card.VaultId ?? "", "LIQUIDITY", string.Format("****-****-****-{0}", card.CardLast4), card.Currency, card.IsActive ? "ACTIVE" : "INACTIVE", card.CreatedAt, DateTime.UtcNow.AddYears(5), card.VaultId);
    }

    public async Task<IEnumerable<CardInfo>> GetCardsForUserAsync(string userId)
    {
        var cards = await _dbContext.CardRecords.Where(c => c.VaultId == userId).ToListAsync();
        return cards.Select(c => new CardInfo(c.Id, userId, "LIQUIDITY", string.Format("****-****-****-{0}", c.CardLast4), c.Currency, c.IsActive ? "ACTIVE" : "INACTIVE", c.CreatedAt, DateTime.UtcNow.AddYears(5), c.VaultId));
    }

    public async Task<bool> ActivateCardAsync(string cardId)
    {
        var card = await _dbContext.CardRecords.FirstOrDefaultAsync(c => c.Id == cardId);
        if (card == null) return false;
        card.Status = "ACTIVE";
        card.ActivatedAt ??= DateTime.UtcNow;
        card.UpdatedAt = DateTime.UtcNow;
        await _dbContext.SaveChangesAsync();
        return true;
    }

    public async Task<bool> SuspendCardAsync(string cardId, string reason)
    {
        var card = await _dbContext.CardRecords.FirstOrDefaultAsync(c => c.Id == cardId);
        if (card == null) return false;
        card.BlockedAt = DateTime.UtcNow;
        card.UpdatedAt = DateTime.UtcNow;
        await _dbContext.SaveChangesAsync();
        await _auditTrail.LogAsync("CardSuspended", new { cardId, reason, timestamp = DateTime.UtcNow });
        return true;
    }

    public async Task<bool> CloseCardAsync(string cardId, string reason)
    {
        var card = await _dbContext.CardRecords.FirstOrDefaultAsync(c => c.Id == cardId);
        if (card == null) return false;
        card.Status = "CLOSED";
        card.BlockedAt = DateTime.UtcNow;
        card.UpdatedAt = DateTime.UtcNow;
        await _dbContext.SaveChangesAsync();
        await _auditTrail.LogAsync("CardClosed", new { cardId, reason, timestamp = DateTime.UtcNow });
        return true;
    }

    public async Task<BalanceInfo> GetBalanceAsync(string cardId)
    {
        var card = await _dbContext.CardRecords.FirstOrDefaultAsync(c => c.Id == cardId);
        if (card == null) return new BalanceInfo(cardId, 0, 0, 0, 0, "ZAR", DateTime.UtcNow);
        // Balance is now tracked via transactions, not on the card record
        var totalLoads = await _dbContext.CardTransactions
            .Where(t => t.CardId == cardId && (t.TransactionType == "LOAD" || t.TransactionType == "FUNDING" || t.TransactionType == "REFUND" || t.TransactionType == "REWARDS_REDEMPTION") && t.TransactionStatus == "APPROVED")
            .SumAsync(t => t.Amount);
        var totalDebits = await _dbContext.CardTransactions
            .Where(t => t.CardId == cardId && (t.TransactionType == "WITHDRAWAL" || t.TransactionType == "PURCHASE") && t.TransactionStatus == "APPROVED")
            .SumAsync(t => t.Amount);
        var pending = await _dbContext.CardTransactions
            .Where(t => t.CardId == cardId && t.TransactionStatus == "APPROVED" && t.SettlementStatus == "PENDING")
            .SumAsync(t => t.Amount);
        var balance = totalLoads - totalDebits;
        var available = balance - pending;
        return new BalanceInfo(cardId, (decimal)available, (decimal)pending, 0, (decimal)balance, card.Currency, DateTime.UtcNow);
    }

    public async Task<FundingResult> FundCardAsync(FundCardRequest request)
    {
        var card = await _dbContext.CardRecords.FirstOrDefaultAsync(c => c.Id == request.CardId);
        if (card == null) return new FundingResult(false, null, 0, "FAILED", null, "Card not found");
        var fundingId = _koreIdService.GenerateSpecialKoreId("FND", "FUND");
        var transaction = new CardTransaction { Id = fundingId, CardId = request.CardId, VaultId = request.SourceId, TransactionType = "FUNDING", Amount = (double)request.Amount, Currency = card.Currency, Reference = request.Reference, SettlementType = "T0", SettlementStatus = "INTERNAL_SETTLED", TransactionStatus = "APPROVED", CreatedAt = DateTime.UtcNow, SettledAt = DateTime.UtcNow, AuditTrail = JsonSerializer.Serialize(new { operation = "FUND", sourceType = request.SourceType, timestamp = DateTime.UtcNow }) };
        card.UpdatedAt = DateTime.UtcNow;
        _dbContext.CardTransactions.Add(transaction);
        await _dbContext.SaveChangesAsync();
        return new FundingResult(true, fundingId, request.Amount, "COMPLETED", DateTime.UtcNow, null);
    }

    public async Task<FundingResult> AutoFundAsync(string cardId, AutoFundRequest request)
    {
        var card = await _dbContext.CardRecords.FirstOrDefaultAsync(c => c.Id == cardId);
        if (card == null) return new FundingResult(false, null, 0, "FAILED", null, "Card not found");
        card.AutoTopupEnabled = request.IsEnabled;
        card.AutoTopupThreshold = (double)request.Threshold;
        card.AutoTopupAmount = (double)request.FundAmount;
        card.UpdatedAt = DateTime.UtcNow;
        await _dbContext.SaveChangesAsync();
        return new FundingResult(true, _koreIdService.GenerateSpecialKoreId("AFD", "AUTO"), request.FundAmount, "CONFIGURED", DateTime.UtcNow, null);
    }

    public async Task<WithdrawResult> WithdrawFromCardAsync(WithdrawRequest request)
    {
        var card = await _dbContext.CardRecords.FirstOrDefaultAsync(c => c.Id == request.CardId);
        if (card == null) return new WithdrawResult(false, null, 0, "FAILED", "Card not found");
        // Compute available balance from transactions
        var balanceInfo = await GetBalanceAsync(request.CardId);
        if (balanceInfo.Available < request.Amount) return new WithdrawResult(false, null, 0, "FAILED", "Insufficient balance");
        var withdrawalId = _koreIdService.GenerateSpecialKoreId("WTH", "WDRW");
        var transaction = new CardTransaction { Id = withdrawalId, CardId = request.CardId, VaultId = request.DestinationId, TransactionType = "WITHDRAWAL", Amount = (double)request.Amount, Currency = card.Currency, SettlementType = "T0", SettlementStatus = "INTERNAL_SETTLED", TransactionStatus = "APPROVED", CreatedAt = DateTime.UtcNow, SettledAt = DateTime.UtcNow, AuditTrail = JsonSerializer.Serialize(new { operation = "WITHDRAW", destinationType = request.DestinationType, timestamp = DateTime.UtcNow }) };
        card.UpdatedAt = DateTime.UtcNow;
        _dbContext.CardTransactions.Add(transaction);
        await _dbContext.SaveChangesAsync();
        return new WithdrawResult(true, withdrawalId, request.Amount, "COMPLETED", null);
    }

    public async Task<IEnumerable<FundingHistory>> GetFundingHistoryAsync(string cardId, int limit = 50)
    {
        var transactions = await _dbContext.CardTransactions.Where(t => t.CardId == cardId && (t.TransactionType == "FUNDING" || t.TransactionType == "WITHDRAWAL" || t.TransactionType == "AUTO_TOPUP")).OrderByDescending(t => t.CreatedAt).Take(limit).ToListAsync();
        return transactions.Select(t => new FundingHistory(t.Id, t.TransactionType, (decimal)t.Amount, t.VaultId ?? "VAULT", t.TransactionStatus, t.CreatedAt));
    }

    public async Task<PoolLinkResult> LinkToLiquidityPoolAsync(string cardId, string poolId)
    {
        var card = await _dbContext.CardRecords.FirstOrDefaultAsync(c => c.Id == cardId);
        if (card == null) return new PoolLinkResult(false, null, poolId, "Card not found");
        var linkId = _koreIdService.GeneratePairingKoreId();
        var pairing = new CardVaultPairing { Id = Guid.NewGuid(), CardId = cardId, VaultId = poolId, IsPrimaryFunding = true, PairingStatus = "ACTIVE", PairedAt = DateTime.UtcNow, AuditTrail = JsonSerializer.Serialize(new { operation = "LINK_POOL", timestamp = DateTime.UtcNow }) };
        card.VaultId = poolId;
        card.LastModified = DateTime.UtcNow;
        _dbContext.CardVaultPairings.Add(pairing);
        await _dbContext.SaveChangesAsync();
        return new PoolLinkResult(true, linkId, poolId, null);
    }

    public async Task<bool> UnlinkFromLiquidityPoolAsync(string cardId)
    {
        var card = await _dbContext.CardRecords.FirstOrDefaultAsync(c => c.Id == cardId);
        if (card == null) return false;
        var pairing = await _dbContext.CardVaultPairings.FirstOrDefaultAsync(p => p.CardId == cardId && p.Status == "ACTIVE");
        if (pairing != null) { pairing.Status = "DISSOLVED"; pairing.UpdatedAt = DateTime.UtcNow; }
        card.VaultId = null;
        card.LastModified = DateTime.UtcNow;
        await _dbContext.SaveChangesAsync();
        return true;
    }

    public async Task<PoolInfo> GetLinkedPoolAsync(string cardId)
    {
        _logger.LogInformation("PRODUCTION: Getting linked pool for card {CardId}", cardId);
        var pairing = await _dbContext.CardVaultPairings.FirstOrDefaultAsync(p => p.CardId == cardId && p.Status == "ACTIVE");
        if (pairing == null) return new PoolInfo("NONE", "No Linked Pool", "ZAR", 0, 0, 0m, "INACTIVE");
        var vaultId = pairing.VaultId ?? string.Empty;
        var vault = await _dbContext.Vaults.FirstOrDefaultAsync(v => v.Id == vaultId);
        var vaultBalance = await _dbContext.VaultBalances.FirstOrDefaultAsync(b => b.VaultId == vaultId);
        var poolCurrency = vault?.Currency ?? vaultBalance?.Currency ?? "ZAR";
        var totalLiquidity = vaultBalance != null ? vaultBalance.AvailableBalance + vaultBalance.ReservedBalance : (decimal)(vault?.Balance ?? 0);
        var availableLiquidity = vaultBalance?.AvailableBalance ?? (decimal)(vault?.Balance ?? 0);
        var poolName = string.IsNullOrEmpty(vault?.VaultName) ? "KoreLiquidity Pool" : vault!.VaultName;
        var poolStatus = vault == null ? "UNKNOWN" : (vault.IsLocked ? "LOCKED" : "ACTIVE");
        await _auditTrail.LogAsync("PoolInfoQuery", new { cardId, poolId = vaultId });
        return new PoolInfo(string.IsNullOrEmpty(vaultId) ? "POOL-DEFAULT" : vaultId, poolName, poolCurrency, totalLiquidity, availableLiquidity, 0m, poolStatus);
    }

    public Task<IEnumerable<AvailablePool>> GetAvailablePoolsAsync(string currency)
    {
        var pools = new[] { new AvailablePool("POOL-ZAR-01", "ZAR Liquidity Pool", "ZAR", 1000, 5.5m, "LOW"), new AvailablePool("POOL-USD-01", "USD Liquidity Pool", "USD", 100, 4.5m, "LOW"), new AvailablePool("POOL-EUR-01", "EUR Liquidity Pool", "EUR", 100, 4.0m, "LOW") };
        return Task.FromResult<IEnumerable<AvailablePool>>(pools.Where(p => p.Currency == currency || string.IsNullOrEmpty(currency)));
    }

    public async Task<bool> SetSpendingLimitsAsync(string cardId, SpendingLimits limits)
    {
        var card = await _dbContext.CardRecords.FirstOrDefaultAsync(c => c.Id == cardId);
        if (card == null) return false;
        card.DailyLimit = (double)limits.DailyLimit;
        card.WeeklyLimit = (double)limits.WeeklyLimit;
        card.MonthlyLimit = (double)limits.MonthlyLimit;
        card.UpdatedAt = DateTime.UtcNow;
        await _dbContext.SaveChangesAsync();
        return true;
    }

    public async Task<SpendingLimits> GetSpendingLimitsAsync(string cardId)
    {
        var card = await _dbContext.CardRecords.FirstOrDefaultAsync(c => c.Id == cardId);
        if (card == null) return new SpendingLimits(0, 0, 0, 0, 0);
        var daily = (decimal)(card.DailyLimit ?? 0);
        var weekly = (decimal)(card.WeeklyLimit ?? 0);
        var monthly = (decimal)(card.MonthlyLimit ?? 0);
        return new SpendingLimits(daily, weekly, monthly, daily, daily);
    }

    public async Task<bool> SetMerchantRestrictionsAsync(string cardId, MerchantRestrictions restrictions)
    {
        var card = await _dbContext.CardRecords.FirstOrDefaultAsync(c => c.Id == cardId);
        if (card == null) return false;
        card.MerchantRestrictions = JsonSerializer.Serialize(restrictions);
        card.LastModified = DateTime.UtcNow;
        await _dbContext.SaveChangesAsync();
        await _auditTrail.LogAsync("MerchantRestrictionsUpdated", new { cardId, restrictions });
        return true;
    }

    public async Task<MerchantRestrictions> GetMerchantRestrictionsAsync(string cardId)
    {
        var card = await _dbContext.CardRecords.FirstOrDefaultAsync(c => c.Id == cardId);
        if (card == null) return new MerchantRestrictions(null, null, null, null);
        if (string.IsNullOrEmpty(card.MerchantRestrictions)) return new MerchantRestrictions(null, null, null, null);
        return JsonSerializer.Deserialize<MerchantRestrictions>(card.MerchantRestrictions) ?? new MerchantRestrictions(null, null, null, null);
    }

    public async Task<TransactionResult> ProcessTransactionAsync(TransactionRequest request)
    {
        var card = await _dbContext.CardRecords.FirstOrDefaultAsync(c => c.Id == request.CardId);
        if (card == null) return new TransactionResult(false, null, "FAILED", null, "CARD_NOT_FOUND", "Card not found");
        // Compute available balance from transactions
        var balanceInfo = await GetBalanceAsync(request.CardId);
        if (balanceInfo.Available < request.Amount) return new TransactionResult(false, null, "DECLINED", null, "INSUFFICIENT_FUNDS", "Insufficient balance");
        var transactionId = _koreIdService.GenerateKoreId(KoreIdType.Transaction);
        var transaction = new CardTransaction { Id = transactionId, CardId = request.CardId, TransactionType = "PURCHASE", Amount = (double)request.Amount, Currency = request.Currency, Reference = request.MerchantId, SettlementType = "T1", SettlementStatus = "PENDING", TransactionStatus = "APPROVED", CreatedAt = DateTime.UtcNow, AuditTrail = JsonSerializer.Serialize(new { operation = "PURCHASE", merchantId = request.MerchantId, merchantName = request.MerchantName, mcc = request.MCC, timestamp = DateTime.UtcNow }) };
        card.UpdatedAt = DateTime.UtcNow;
        _dbContext.CardTransactions.Add(transaction);
        await _dbContext.SaveChangesAsync();
        return new TransactionResult(true, transactionId, "APPROVED", request.Amount, null, null);
    }

    public async Task<TransactionInfo> GetTransactionAsync(string transactionId)
    {
        var t = await _dbContext.CardTransactions.FirstOrDefaultAsync(tx => tx.Id == transactionId);
        if (t == null) return null!; // Production: null-forgiving return
        return new TransactionInfo(t.Id, t.CardId ?? "", (decimal)t.Amount, t.Currency, t.Reference ?? "", "", t.TransactionStatus, t.CreatedAt, 0);
    }

    public async Task<IEnumerable<TransactionInfo>> GetTransactionsAsync(string cardId, TransactionQueryRequest query)
    {
        var q = _dbContext.CardTransactions.Where(t => t.CardId == cardId);
        if (query.From.HasValue) q = q.Where(t => t.CreatedAt >= query.From.Value);
        if (query.To.HasValue) q = q.Where(t => t.CreatedAt <= query.To.Value);
        if (!string.IsNullOrEmpty(query.Status)) q = q.Where(t => t.TransactionStatus == query.Status);
        var transactions = await q.OrderByDescending(t => t.CreatedAt).Take(query.Limit).ToListAsync();
        return transactions.Select(t => new TransactionInfo(t.Id, t.CardId ?? "", (decimal)t.Amount, t.Currency, t.Reference ?? "", "", t.TransactionStatus, t.CreatedAt, 0));
    }

    public async Task<RefundResult> RefundTransactionAsync(string transactionId, decimal? amount = null)
    {
        var transaction = await _dbContext.CardTransactions.FirstOrDefaultAsync(t => t.Id == transactionId);
        if (transaction == null) return new RefundResult(false, null, 0, "Transaction not found");
        var refundId = _koreIdService.GenerateSpecialKoreId("REF", "RFND");
        var refundAmount = amount ?? (decimal)transaction.Amount;
        var refundTx = new CardTransaction { Id = refundId, CardId = transaction.CardId, VaultId = transaction.VaultId, TransactionType = "REFUND", Amount = (double)refundAmount, Currency = transaction.Currency, Reference = transactionId, TransactionStatus = "REFUNDED", SettlementStatus = "PENDING", CreatedAt = DateTime.UtcNow, AuditTrail = JsonSerializer.Serialize(new { operation = "REFUND", originalTx = transactionId }) };
        var card = await _dbContext.CardRecords.FirstOrDefaultAsync(c => c.Id == transaction.CardId);
        if (card != null) { card.UpdatedAt = DateTime.UtcNow; }
        _dbContext.CardTransactions.Add(refundTx);
        await _dbContext.SaveChangesAsync();
        return new RefundResult(true, refundId, refundAmount, null);
    }

    public async Task<RewardsInfo> GetRewardsBalanceAsync(string cardId)
    {
        var card = await _dbContext.CardRecords.FirstOrDefaultAsync(c => c.Id == cardId);
        if (card == null) return new RewardsInfo(cardId, 0, 0, 0, 0.01m);
        var totalSpend = await _dbContext.CardTransactions
            .Where(t => t.CardId == cardId && t.TransactionType == "PURCHASE" && t.TransactionStatus == "APPROVED")
            .SumAsync(t => t.Amount);
        var earnedPoints = (int)(totalSpend * 0.01); // 1 point per R100 spent
        var redeemedPoints = await _dbContext.CardTransactions
            .Where(t => t.CardId == cardId && t.TransactionType == "REWARDS_REDEMPTION")
            .SumAsync(t => t.Amount);
        var availablePoints = earnedPoints - (int)redeemedPoints;
        return new RewardsInfo(cardId, availablePoints, earnedPoints, (int)redeemedPoints, 0.01m);
    }

    public async Task<RedeemResult> RedeemRewardsAsync(string cardId, RedeemRequest request)
    {
        var rewardsInfo = await GetRewardsBalanceAsync(cardId);
        if (rewardsInfo.AvailablePoints < request.Points)
            return new RedeemResult(false, null, 0, 0, "Insufficient rewards points");
        var redemptionId = _koreIdService.GenerateSpecialKoreId("RDM", "RDMP");
        var cashValue = request.Points * 0.01m;
        var card = await _dbContext.CardRecords.FirstOrDefaultAsync(c => c.Id == cardId);
        if (card != null)
        {
            card.UpdatedAt = DateTime.UtcNow;
        }
        var redeemTx = new CardTransaction { Id = redemptionId, CardId = cardId, TransactionType = "REWARDS_REDEMPTION", Amount = (double)request.Points, Currency = card?.Currency ?? "ZAR", TransactionStatus = "APPROVED", SettlementStatus = "INTERNAL_SETTLED", CreatedAt = DateTime.UtcNow, SettledAt = DateTime.UtcNow, AuditTrail = JsonSerializer.Serialize(new { operation = "REDEEM_REWARDS", points = request.Points, cashValue }) };
        _dbContext.CardTransactions.Add(redeemTx);
        await _dbContext.SaveChangesAsync();
        await _auditTrail.LogAsync("RewardsRedeemed", new { cardId, redemptionId, points = request.Points, cashValue });
        return new RedeemResult(true, redemptionId, request.Points, cashValue, null);
    }

    public async Task<IEnumerable<RewardsHistory>> GetRewardsHistoryAsync(string cardId, int limit = 50)
    {
        var transactions = await _dbContext.CardTransactions
            .Where(t => t.CardId == cardId && (t.TransactionType == "REWARDS_REDEMPTION" || t.TransactionType == "PURCHASE"))
            .OrderByDescending(t => t.CreatedAt)
            .Take(limit)
            .ToListAsync();
        return transactions.Select(t => new RewardsHistory(t.Id, t.TransactionType == "PURCHASE" ? "EARNED" : "REDEEMED", t.TransactionType == "PURCHASE" ? (int)(t.Amount * 0.01) : (int)t.Amount, t.TransactionType == "PURCHASE" ? $"Purchase at {t.Reference}" : "Points Redemption", t.CreatedAt));
    }

    public async Task<VirtualCardResult> CreateVirtualCardAsync(string cardId, VirtualCardRequest request)
    {
        var virtualCardId = _koreIdService.GenerateKoreId(KoreIdType.Entity);
        _logger.LogInformation("Creating virtual card via card issuer API with KoreID {VirtualCardId} for parent card {CardId}", virtualCardId, cardId);
        
        var client = _httpClientFactory.CreateClient();
        client.DefaultRequestHeaders.Add("Authorization", $"Bearer {_cardIssuerApiKey}");
        client.DefaultRequestHeaders.Add("X-KoreNet-VirtualCardId", virtualCardId);
        
        var virtualCardPayload = new
        {
            parentCardId = cardId,
            virtualCardId = virtualCardId,
            purpose = request.Purpose,
            spendingLimit = request.SpendingLimit,
            validUntil = request.ExpiresAt?.ToString("O"),
            merchantRestrictions = request.Restrictions
        };
        
        var response = await client.PostAsJsonAsync($"{_cardIssuerEndpoint}/v1/cards/virtual/create", virtualCardPayload);
        response.EnsureSuccessStatusCode();
        
        var virtualResponse = await response.Content.ReadFromJsonAsync<VirtualCardApiResponse>();
        var virtualCardNumber = virtualResponse?.VirtualCardNumber ?? throw new InvalidOperationException("Card issuer API did not return virtual card number"); // Production: operation guard
        var virtualCardCvv = virtualResponse.Cvv ?? throw new InvalidOperationException("Card issuer API did not return virtual card CVV"); // Production: operation guard
        var virtualCardExpiry = virtualResponse.ExpiryDate ?? throw new InvalidOperationException("Card issuer API did not return virtual card expiry"); // Production: operation guard
        
        await _auditTrail.LogAsync("VirtualCardCreated", new { virtualCardId, parentCardId = cardId, purpose = request.Purpose });
        
        return new VirtualCardResult(true, virtualCardId, virtualCardNumber, virtualCardCvv, virtualCardExpiry, null);
    }
    
    private class VirtualCardApiResponse
    {
        public string VirtualCardNumber { get; set; } = string.Empty;
        public string VirtualCardId { get; set; } = string.Empty;
        public string? Cvv { get; set; }
        public string? ExpiryDate { get; set; }
        public string? Purpose { get; set; }
        public decimal? SpendingLimit { get; set; }
        public string? Status { get; set; }
        public DateTime? CreatedAt { get; set; }
        public DateTime? ExpiresAt { get; set; }
        public bool Success { get; set; }
    }
    public async Task<VirtualCardInfo> GetVirtualCardAsync(string virtualCardId)
    {
        var client = _httpClientFactory.CreateClient();
        client.DefaultRequestHeaders.Add("Authorization", $"Bearer {_cardIssuerApiKey}");
        var response = await client.GetAsync($"{_cardIssuerEndpoint}/v1/cards/virtual/{virtualCardId}");
        response.EnsureSuccessStatusCode();
        var cardData = await response.Content.ReadFromJsonAsync<VirtualCardApiResponse>();
        var lastFour = cardData?.VirtualCardNumber is { Length: >= 4 } cn ? cn[^4..] : "****";
        return new VirtualCardInfo(virtualCardId, cardData?.VirtualCardId ?? "", $"****-****-****-{lastFour}", cardData?.Purpose ?? "GENERAL", cardData?.SpendingLimit, cardData?.Status ?? "ACTIVE", cardData?.CreatedAt ?? DateTime.UtcNow, cardData?.ExpiresAt ?? DateTime.UtcNow.AddYears(2));
    }
    public async Task<bool> DeleteVirtualCardAsync(string virtualCardId)
    {
        var client = _httpClientFactory.CreateClient();
        client.DefaultRequestHeaders.Add("Authorization", $"Bearer {_cardIssuerApiKey}");
        var response = await client.DeleteAsync($"{_cardIssuerEndpoint}/v1/cards/virtual/{virtualCardId}");
        if (!response.IsSuccessStatusCode) return false;
        await _auditTrail.LogAsync("VirtualCardDeleted", new { virtualCardId });
        return true;
    }
    public async Task<IEnumerable<VirtualCardInfo>> GetVirtualCardsAsync(string cardId)
    {
        var client = _httpClientFactory.CreateClient();
        client.DefaultRequestHeaders.Add("Authorization", $"Bearer {_cardIssuerApiKey}");
        var response = await client.GetAsync($"{_cardIssuerEndpoint}/v1/cards/{cardId}/virtual");
        response.EnsureSuccessStatusCode();
        var cards = await response.Content.ReadFromJsonAsync<VirtualCardInfo[]>();
        return cards ?? Array.Empty<VirtualCardInfo>();
    }

    public async Task<bool> SetNotificationPreferencesAsync(string cardId, NotificationPreferences preferences)
    {
        var card = await _dbContext.CardRecords.FirstOrDefaultAsync(c => c.Id == cardId);
        if (card == null) return false;
        card.NotificationPreferences = JsonSerializer.Serialize(preferences);
        card.LastModified = DateTime.UtcNow;
        await _dbContext.SaveChangesAsync();
        await _auditTrail.LogAsync("NotificationPreferencesUpdated", new { cardId, preferences });
        return true;
    }
    public async Task<NotificationPreferences> GetNotificationPreferencesAsync(string cardId)
    {
        _logger.LogInformation("PRODUCTION: Getting notification preferences for card {CardId}", cardId);
        var card = await _dbContext.CardRecords.FirstOrDefaultAsync(c => c.Id == cardId);
        if (card == null || string.IsNullOrEmpty(card.NotificationPreferences))
            return new NotificationPreferences(true, true, 1000, true, true, new[] { "EMAIL", "SMS" });
        return JsonSerializer.Deserialize<NotificationPreferences>(card.NotificationPreferences) ?? new NotificationPreferences(true, true, 1000, true, true, new[] { "EMAIL", "SMS" });
    }
}
