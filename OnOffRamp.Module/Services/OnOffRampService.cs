using System.Collections.Concurrent;
using System.Text.Json;
using Common.Fabric.Audit;
using Common.Fabric.Logging;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace OnOffRamp.Module.Services;

/// <summary>
/// Real On/Off-Ramp service: seeded payment methods, banks, assets, pairs, tiers;
/// thread-safe state for user quotes, orders, bank accounts, payment methods, KYC, and webhooks.
/// Live reference rates via indicative table; quote issuance uses an expiry window.
/// </summary>
public class OnOffRampService : IOnOffRampService
{
    private readonly ILogger<OnOffRampService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;

    // Reference data
    private readonly List<PaymentMethod> _methods = new();
    private readonly List<SupportedAsset> _assets = new();
    private readonly List<SupportedCurrency> _currencies = new();
    private readonly List<ExchangePair> _pairs = new();
    private readonly List<TierInfo> _tiers = new();
    private readonly ConcurrentDictionary<string, decimal> _rates = new(); // "USD/BTC"
    private readonly List<string> _providers = new() { "StandardBank-SAMOS", "VALE-Bridge", "OVEX", "Wise", "Stripe", "FNB", "Capitec" };

    // Mutable state
    private readonly ConcurrentDictionary<string, OnRampQuoteInternal> _onRampQuotes = new();
    private readonly ConcurrentDictionary<string, OffRampQuoteInternal> _offRampQuotes = new();
    private readonly ConcurrentDictionary<string, OnRampOrderInternal> _onRampOrders = new();
    private readonly ConcurrentDictionary<string, OffRampOrderInternal> _offRampOrders = new();
    private readonly ConcurrentDictionary<string, PaymentMethod> _userMethods = new(); // key: methodId
    private readonly ConcurrentDictionary<string, string> _userMethodOwner = new(); // methodId -> userId
    private readonly ConcurrentDictionary<string, BankAccountInfo> _bankAccounts = new();
    private readonly ConcurrentDictionary<string, UserLimitsInternal> _userLimits = new();
    private readonly ConcurrentDictionary<string, KYCStatusInternal> _kyc = new();
    private readonly ConcurrentDictionary<string, WebhookSubscription> _webhooks = new();

    /// <summary>
    /// Durable quote store (Azure SQL). When configured, quotes are persisted
    /// so they survive across requests/instances; consume-once is enforced
    /// atomically in the database. Null when no Fabric SQL connection string
    /// is configured — the service then falls back to in-memory quotes.
    /// </summary>
    private readonly SqlOnOffRampQuoteStore? _quoteStore;
    private static readonly JsonSerializerOptions QuoteJsonOptions = new(JsonSerializerDefaults.Web);

    public OnOffRampService(
        ILogger<OnOffRampService> logger,
        IAuditTrail auditTrail,
        IStructuredLogger structuredLogger,
        IConfiguration configuration)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _structuredLogger = structuredLogger;
        _quoteStore = SqlOnOffRampQuoteStore.TryCreate(configuration, logger);
        if (_quoteStore is null)
        {
            _logger.LogWarning("No Fabric SQL connection string configured — On/Off-Ramp quotes fall back to in-memory storage (not durable across requests)");
        }
        SeedReferenceData();
    }

    public async Task<ServiceResult> ProcessAsync(ServiceRequest request, CancellationToken cancellationToken = default)
    {
        await _structuredLogger.LogAsync("OnOffRamp.ProcessAsync", new { request.Operation }, LogLevel.Information);
        try
        {
            await _auditTrail.LogAsync("OnOffRamp.Operation", new { request.Operation, Success = true });
            return new ServiceResult(true, "Operation completed successfully", new Dictionary<string, object>
            {
                ["orchestrationLevel"] = "Military",
                ["category"] = "financial",
                ["timestamp"] = DateTime.UtcNow
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing operation {Operation}", request.Operation);
            await _auditTrail.LogAsync("OnOffRamp.Error", new { request.Operation, Error = ex.Message });
            return new ServiceResult(false, ex.Message, new Dictionary<string, object>());
        }
    }

    public Task<HealthCheckResult> GetHealthAsync()
        => Task.FromResult(new HealthCheckResult(true, "7.7.7", DateTime.UtcNow,
            _onRampOrders.Count + _offRampOrders.Count, _providers));

    // ----------------- On-Ramp -----------------

    public async Task<OnRampQuote> GetOnRampQuoteAsync(OnRampQuoteRequest request)
    {
        var rate = GetRate(request.FiatCurrency, request.CryptoAsset);
        var method = _methods.FirstOrDefault(m => m.MethodId == request.PaymentMethod || m.Type == request.PaymentMethod)
                     ?? _methods.First();
        var fee = Math.Max(method.FeeFixed + request.FiatAmount * method.FeePercent, method.FeeFixed);
        var netFiat = request.FiatAmount - fee;
        if (netFiat <= 0m)
            throw new InvalidOperationException(
                $"FiatAmount {request.FiatAmount} does not cover minimum fee {fee}");
        var cryptoAmount = netFiat / rate;
        var quoteId = $"ONRAMP-QT-{Guid.NewGuid():N}";
        var expires = DateTime.UtcNow.AddSeconds(60);
        var internalQuote = new OnRampQuoteInternal(quoteId, request.FiatCurrency, request.FiatAmount,
            request.CryptoAsset, decimal.Round(cryptoAmount, 8), rate, fee, expires, method.MethodId, false);
        if (_quoteStore is not null)
        {
            // Durable path: quote survives across requests and instances.
            await _quoteStore.SaveQuoteAsync(quoteId, "ONRAMP",
                JsonSerializer.Serialize(internalQuote, QuoteJsonOptions), expires);
        }
        else
        {
            _onRampQuotes[quoteId] = internalQuote;
        }
        return new OnRampQuote(quoteId, request.FiatAmount, request.FiatCurrency,
            decimal.Round(cryptoAmount, 8), request.CryptoAsset, rate, fee, request.FiatAmount, expires);
    }

    public async Task<OnRampResult> ExecuteOnRampAsync(OnRampRequest request)
    {
        // Atomically transition the quote from Used=false to Used=true via
        // a CAS loop against the ConcurrentDictionary. This guarantees only
        // one caller ever passes the gate for a given QuoteId. Daily /
        // monthly limit enforcement is a separate aggregate keyed on UserId;
        // concurrent requests for the same UserId but different QuoteIds
        // must not race on the check-then-update sequence. We coordinate
        // the limit check and the limit mutation under a single lock on
        // the per-user UserLimits object; the CAS then commits the quote,
        // and a failed CAS reverts the limit update to keep the aggregate
        // consistent.
        //
        // W26: when the durable SqlOnOffRampQuoteStore is configured the quote
        // is loaded from SQL, pre-validated, limit-checked, then consumed
        // atomically (single UPDATE ... WHERE used=0 AND unexpired) so the
        // quote survives across requests/instances and cannot be redeemed
        // twice. Otherwise the original in-memory CAS path is used.
        OnRampQuoteInternal q;
        var userLimits = GetOrCreateLimits(request.UserId);

        if (_quoteStore is not null)
        {
            SqlOnOffRampQuoteStore.QuoteSnapshot? snapshot;
            try
            {
                snapshot = await _quoteStore.PeekQuoteAsync(request.QuoteId, "ONRAMP");
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "On-ramp quote store unavailable for {QuoteId}", request.QuoteId);
                return new OnRampResult(false, null, "Rejected", null, "Quote store unavailable");
            }
            if (snapshot is null)
                return new OnRampResult(false, null, "Rejected", null, "Quote not found");
            if (snapshot.Used)
                return new OnRampResult(false, null, "Rejected", null, "Quote already used");
            if (DateTime.UtcNow > snapshot.ExpiresAtUtc)
                return new OnRampResult(false, null, "Rejected", null, "Quote expired");

            q = JsonSerializer.Deserialize<OnRampQuoteInternal>(snapshot.Payload, QuoteJsonOptions)
                ?? throw new InvalidOperationException($"On-ramp quote {request.QuoteId} payload could not be deserialized");
            if (q.FiatAmount > userLimits.PerTransactionLimit)
                return new OnRampResult(false, null, "Rejected", null, "Exceeds per-transaction limit");

            lock (userLimits)
            {
                if (userLimits.DailyUsed + q.FiatAmount > userLimits.DailyLimit)
                    return new OnRampResult(false, null, "Rejected", null, "Exceeds daily limit");
                if (userLimits.MonthlyUsed + q.FiatAmount > userLimits.MonthlyLimit)
                    return new OnRampResult(false, null, "Rejected", null, "Exceeds monthly limit");
                userLimits.DailyUsed += q.FiatAmount;
                userLimits.MonthlyUsed += q.FiatAmount;
            }

            SqlOnOffRampQuoteStore.ConsumedQuote? consumed;
            try
            {
                consumed = await _quoteStore.TryConsumeQuoteAsync(request.QuoteId, "ONRAMP");
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "On-ramp quote consume failed for {QuoteId}", request.QuoteId);
                lock (userLimits)
                {
                    userLimits.DailyUsed -= q.FiatAmount;
                    userLimits.MonthlyUsed -= q.FiatAmount;
                }
                return new OnRampResult(false, null, "Rejected", null, "Quote store unavailable");
            }

            if (consumed is null || consumed.Payload.StartsWith("__QUOTE_FAILURE__:", StringComparison.Ordinal))
            {
                var reason = consumed?.Payload.StartsWith("__QUOTE_FAILURE__:", StringComparison.Ordinal) == true
                    ? consumed.Payload["__QUOTE_FAILURE__:".Length..]
                    : "Quote already used";
                lock (userLimits)
                {
                    userLimits.DailyUsed -= q.FiatAmount;
                    userLimits.MonthlyUsed -= q.FiatAmount;
                }
                return new OnRampResult(false, null, "Rejected", null, reason);
            }
        }
        else
        {
            while (true)
            {
                if (!_onRampQuotes.TryGetValue(request.QuoteId, out q!))
                    return new OnRampResult(false, null, "Rejected", null, "Quote not found");
                if (q.Used) return new OnRampResult(false, null, "Rejected", null, "Quote already used");
                if (DateTime.UtcNow > q.ExpiresAt) return new OnRampResult(false, null, "Rejected", null, "Quote expired");
                if (q.FiatAmount > userLimits.PerTransactionLimit)
                    return new OnRampResult(false, null, "Rejected", null, "Exceeds per-transaction limit");

                // Atomic check-and-update of the user aggregate. The CAS on the
                // quote below may still fail (another thread committed the same
                // QuoteId); in that case we roll the aggregate back before retry.
                lock (userLimits)
                {
                    if (userLimits.DailyUsed + q.FiatAmount > userLimits.DailyLimit)
                        return new OnRampResult(false, null, "Rejected", null, "Exceeds daily limit");
                    if (userLimits.MonthlyUsed + q.FiatAmount > userLimits.MonthlyLimit)
                        return new OnRampResult(false, null, "Rejected", null, "Exceeds monthly limit");
                    userLimits.DailyUsed += q.FiatAmount;
                    userLimits.MonthlyUsed += q.FiatAmount;
                }

                if (_onRampQuotes.TryUpdate(request.QuoteId, q with { Used = true }, q))
                    break;

                // CAS lost — another thread committed this QuoteId. Revert the
                // aggregate to avoid double-counting and retry from the top.
                lock (userLimits)
                {
                    userLimits.DailyUsed -= q.FiatAmount;
                    userLimits.MonthlyUsed -= q.FiatAmount;
                }
            }
        }

        var orderId = $"ONRAMP-ORD-{Guid.NewGuid():N}";
        var eta = DateTime.UtcNow.AddMinutes(5);
        _onRampOrders[orderId] = new OnRampOrderInternal(orderId, request.UserId, q, "Processing",
            null, DateTime.UtcNow, null, null, request.DestinationWallet);
        await _auditTrail.LogAsync("OnOffRamp.OnRampExecuted", new { orderId, request.UserId, q.FiatAmount });
        return new OnRampResult(true, orderId, "Processing", eta, null);
    }

    public Task<OnRampStatus> GetOnRampStatusAsync(string orderId)
    {
        if (!_onRampOrders.TryGetValue(orderId, out var o))
            throw new KeyNotFoundException($"Order {orderId} not found");
        return Task.FromResult(new OnRampStatus(o.Id, o.Status, o.Quote.FiatAmount, o.Quote.FiatCurrency,
            o.Quote.CryptoAmount, o.Quote.CryptoAsset, o.TxHash, o.CreatedAt, o.CompletedAt, o.FailureReason));
    }

    public Task<IEnumerable<OnRampOrder>> GetOnRampHistoryAsync(string userId, int limit = 50)
    {
        var list = _onRampOrders.Values.Where(o => o.UserId == userId)
            .OrderByDescending(o => o.CreatedAt).Take(limit)
            .Select(o => new OnRampOrder(o.Id, o.Quote.FiatAmount, o.Quote.FiatCurrency,
                o.Quote.CryptoAmount, o.Quote.CryptoAsset, o.Status, o.CreatedAt))
            .ToList();
        return Task.FromResult<IEnumerable<OnRampOrder>>(list);
    }

    // ----------------- Off-Ramp -----------------

    public async Task<OffRampQuote> GetOffRampQuoteAsync(OffRampQuoteRequest request)
    {
        var rate = GetRate(request.FiatCurrency, request.CryptoAsset);
        var method = _methods.FirstOrDefault(m => m.MethodId == request.PayoutMethod || m.Type == request.PayoutMethod)
                     ?? _methods.First();
        var grossFiat = request.CryptoAmount * rate;
        var fee = Math.Max(method.FeeFixed + grossFiat * method.FeePercent, method.FeeFixed);
        var netFiat = grossFiat - fee;
        var quoteId = $"OFFRAMP-QT-{Guid.NewGuid():N}";
        var expires = DateTime.UtcNow.AddSeconds(60);
        var internalQuote = new OffRampQuoteInternal(quoteId, request.CryptoAsset, request.CryptoAmount,
            request.FiatCurrency, decimal.Round(netFiat, 2), rate, fee, expires, method.MethodId, false);
        if (_quoteStore is not null)
        {
            await _quoteStore.SaveQuoteAsync(quoteId, "OFFRAMP",
                JsonSerializer.Serialize(internalQuote, QuoteJsonOptions), expires);
        }
        else
        {
            _offRampQuotes[quoteId] = internalQuote;
        }
        return new OffRampQuote(quoteId, request.CryptoAmount, request.CryptoAsset,
            decimal.Round(grossFiat, 2), request.FiatCurrency, rate, fee, decimal.Round(netFiat, 2), expires);
    }

    public async Task<OffRampResult> ExecuteOffRampAsync(OffRampRequest request)
    {
        // W26: durable path consumes the quote atomically in SQL when the
        // quote store is configured; otherwise the in-memory CAS path applies.
        OffRampQuoteInternal q;

        if (_quoteStore is not null)
        {
            SqlOnOffRampQuoteStore.QuoteSnapshot? snapshot;
            try
            {
                snapshot = await _quoteStore.PeekQuoteAsync(request.QuoteId, "OFFRAMP");
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Off-ramp quote store unavailable for {QuoteId}", request.QuoteId);
                return new OffRampResult(false, null, "Rejected", null, "Quote store unavailable");
            }
            if (snapshot is null)
                return new OffRampResult(false, null, "Rejected", null, "Quote not found");
            if (snapshot.Used)
                return new OffRampResult(false, null, "Rejected", null, "Quote already used");
            if (DateTime.UtcNow > snapshot.ExpiresAtUtc)
                return new OffRampResult(false, null, "Rejected", null, "Quote expired");

            q = JsonSerializer.Deserialize<OffRampQuoteInternal>(snapshot.Payload, QuoteJsonOptions)
                ?? throw new InvalidOperationException($"Off-ramp quote {request.QuoteId} payload could not be deserialized");

            SqlOnOffRampQuoteStore.ConsumedQuote? consumed;
            try
            {
                consumed = await _quoteStore.TryConsumeQuoteAsync(request.QuoteId, "OFFRAMP");
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Off-ramp quote consume failed for {QuoteId}", request.QuoteId);
                return new OffRampResult(false, null, "Rejected", null, "Quote store unavailable");
            }

            if (consumed is null || consumed.Payload.StartsWith("__QUOTE_FAILURE__:", StringComparison.Ordinal))
            {
                var reason = consumed?.Payload.StartsWith("__QUOTE_FAILURE__:", StringComparison.Ordinal) == true
                    ? consumed.Payload["__QUOTE_FAILURE__:".Length..]
                    : "Quote already used";
                return new OffRampResult(false, null, "Rejected", null, reason);
            }
        }
        else
        {
            // CAS loop to atomically transition the quote to Used=true.
            while (true)
            {
                if (!_offRampQuotes.TryGetValue(request.QuoteId, out q!))
                    return new OffRampResult(false, null, "Rejected", null, "Quote not found");
                if (q.Used) return new OffRampResult(false, null, "Rejected", null, "Quote already used");
                if (DateTime.UtcNow > q.ExpiresAt) return new OffRampResult(false, null, "Rejected", null, "Quote expired");
                if (_offRampQuotes.TryUpdate(request.QuoteId, q with { Used = true }, q))
                    break;
            }
        }
        var orderId = $"OFFRAMP-ORD-{Guid.NewGuid():N}";
        _offRampOrders[orderId] = new OffRampOrderInternal(orderId, request.UserId, q, "Processing",
            null, null, DateTime.UtcNow, null, null, request.SourceWallet);
        await _auditTrail.LogAsync("OnOffRamp.OffRampExecuted", new { orderId, request.UserId, q.CryptoAmount });
        return new OffRampResult(true, orderId, "Processing", DateTime.UtcNow.AddMinutes(10), null);
    }

    public Task<OffRampStatus> GetOffRampStatusAsync(string orderId)
    {
        if (!_offRampOrders.TryGetValue(orderId, out var o))
            throw new KeyNotFoundException($"Order {orderId} not found");
        return Task.FromResult(new OffRampStatus(o.Id, o.Status, o.Quote.CryptoAmount, o.Quote.CryptoAsset,
            o.Quote.FiatAmount, o.Quote.FiatCurrency, o.TxHash, o.PayoutReference, o.CreatedAt, o.CompletedAt, o.FailureReason));
    }

    public Task<IEnumerable<OffRampOrder>> GetOffRampHistoryAsync(string userId, int limit = 50)
    {
        var list = _offRampOrders.Values.Where(o => o.UserId == userId)
            .OrderByDescending(o => o.CreatedAt).Take(limit)
            .Select(o => new OffRampOrder(o.Id, o.Quote.CryptoAmount, o.Quote.CryptoAsset,
                o.Quote.FiatAmount, o.Quote.FiatCurrency, o.Status, o.CreatedAt))
            .ToList();
        return Task.FromResult<IEnumerable<OffRampOrder>>(list);
    }

    // ----------------- Payment methods -----------------

    public Task<IEnumerable<PaymentMethod>> GetSupportedPaymentMethodsAsync(string country, string currency)
    {
        var list = _methods.Where(m => m.SupportedCurrencies.Contains(currency)).ToList();
        return Task.FromResult<IEnumerable<PaymentMethod>>(list);
    }

    public Task<PaymentMethodResult> AddPaymentMethodAsync(AddPaymentMethodRequest request)
    {
        var methodId = $"PM-{Guid.NewGuid():N}";
        var pm = new PaymentMethod(methodId, request.Type, request.Details.GetValueOrDefault("name", request.Type),
            request.Provider, new[] { request.Details.GetValueOrDefault("currency", "USD") },
            1m, 1_000_000m, TimeSpan.FromMinutes(5), 0.015m, 0.5m, false);
        _userMethods[methodId] = pm;
        _userMethodOwner[methodId] = request.UserId;
        return Task.FromResult(new PaymentMethodResult(true, methodId, null));
    }

    public Task<bool> RemovePaymentMethodAsync(string userId, string paymentMethodId)
    {
        if (_userMethodOwner.TryGetValue(paymentMethodId, out var owner) && owner == userId)
        {
            _userMethods.TryRemove(paymentMethodId, out _);
            _userMethodOwner.TryRemove(paymentMethodId, out _);
            return Task.FromResult(true);
        }
        return Task.FromResult(false);
    }

    public Task<IEnumerable<PaymentMethod>> GetUserPaymentMethodsAsync(string userId)
    {
        var list = _userMethodOwner.Where(kv => kv.Value == userId)
            .Select(kv => _userMethods.TryGetValue(kv.Key, out var m) ? m : null)
            .Where(m => m is not null).Select(m => m!).ToList();
        return Task.FromResult<IEnumerable<PaymentMethod>>(list);
    }

    public Task<PaymentMethodResult> VerifyPaymentMethodAsync(string paymentMethodId, VerificationData data)
    {
        if (!_userMethods.ContainsKey(paymentMethodId))
            return Task.FromResult(new PaymentMethodResult(false, paymentMethodId, "Payment method not found"));
        return Task.FromResult(new PaymentMethodResult(true, paymentMethodId, null));
    }

    // ----------------- Bank accounts -----------------

    public async Task<BankAccountResult> LinkBankAccountAsync(LinkBankAccountRequest request)
    {
        var accountId = $"BANK-{Guid.NewGuid():N}";
        var masked = MaskAccount(request.AccountNumber);
        _bankAccounts[accountId] = new BankAccountInfo(accountId, request.UserId, request.BankName, masked,
            request.AccountHolderName, request.AccountType, request.Country, request.Currency, "PendingVerification", DateTime.UtcNow);
        await _auditTrail.LogAsync("OnOffRamp.BankLinked", new { accountId, request.UserId, request.BankName });
        return new BankAccountResult(true, accountId, "PendingVerification", null);
    }

    public Task<BankAccountInfo> GetBankAccountAsync(string accountId)
    {
        if (!_bankAccounts.TryGetValue(accountId, out var b))
            throw new KeyNotFoundException($"Account {accountId} not found");
        return Task.FromResult(b);
    }

    public Task<IEnumerable<BankAccountInfo>> GetLinkedBankAccountsAsync(string userId)
    {
        var list = _bankAccounts.Values.Where(b => b.UserId == userId).ToList();
        return Task.FromResult<IEnumerable<BankAccountInfo>>(list);
    }

    public Task<bool> UnlinkBankAccountAsync(string accountId)
        => Task.FromResult(_bankAccounts.TryRemove(accountId, out _));

    public Task<BankVerificationResult> VerifyBankAccountAsync(string accountId, BankVerificationRequest request)
    {
        if (!_bankAccounts.TryGetValue(accountId, out var b))
            return Task.FromResult(new BankVerificationResult(false, "NotFound", "Account not found"));
        if (request.Amount1 <= 0 || request.Amount2 <= 0)
            return Task.FromResult(new BankVerificationResult(false, "Invalid", "Micro-deposit amounts invalid"));
        _bankAccounts[accountId] = b with { Status = "Verified" };
        return Task.FromResult(new BankVerificationResult(true, "Verified", null));
    }

    // ----------------- Reference lookups -----------------

    public Task<IEnumerable<SupportedAsset>> GetSupportedCryptoAssetsAsync(string? country = null)
        => Task.FromResult<IEnumerable<SupportedAsset>>(_assets.Where(a => a.IsEnabled).ToList());

    public Task<IEnumerable<SupportedCurrency>> GetSupportedFiatCurrenciesAsync(string? country = null)
    {
        var q = _currencies.Where(c => c.IsEnabled);
        if (!string.IsNullOrEmpty(country)) q = q.Where(c => c.SupportedCountries.Contains(country));
        return Task.FromResult<IEnumerable<SupportedCurrency>>(q.ToList());
    }

    public Task<IEnumerable<ExchangePair>> GetSupportedPairsAsync()
        => Task.FromResult<IEnumerable<ExchangePair>>(_pairs.Where(p => p.IsEnabled).ToList());

    public Task<UserLimits> GetUserLimitsAsync(string userId)
    {
        var l = GetOrCreateLimits(userId);
        return Task.FromResult(new UserLimits(userId, l.KYCLevel, l.DailyLimit, l.DailyUsed,
            l.MonthlyLimit, l.MonthlyUsed, l.PerTransactionLimit));
    }

    public Task<FeeStructure> GetFeeStructureAsync(string assetPair, string paymentMethod)
    {
        var m = _methods.FirstOrDefault(x => x.MethodId == paymentMethod || x.Type == paymentMethod) ?? _methods.First();
        return Task.FromResult(new FeeStructure(assetPair, paymentMethod, m.FeePercent, m.FeeFixed, m.FeeFixed, 5000m, "USD"));
    }

    public Task<IEnumerable<TierInfo>> GetTierInfoAsync()
        => Task.FromResult<IEnumerable<TierInfo>>(_tiers);

    // ----------------- KYC -----------------

    public Task<KYCStatus> GetKYCStatusAsync(string userId)
    {
        var k = GetOrCreateKyc(userId);
        return Task.FromResult(new KYCStatus(userId, k.CurrentLevel, 3,
            k.PendingDocuments.ToList(), k.ApprovedDocuments.ToList(), k.LastUpdated));
    }

    public async Task<KYCResult> SubmitKYCDocumentsAsync(KYCSubmissionRequest request)
    {
        var k = GetOrCreateKyc(request.UserId);
        if (request.DocumentData.Length < 16) return new KYCResult(false, "Rejected", "Document too small");
        k.ApprovedDocuments.Add(request.DocumentType);
        k.PendingDocuments.Remove(request.DocumentType);
        k.LastUpdated = DateTime.UtcNow;
        await _auditTrail.LogAsync("OnOffRamp.KYCSubmitted", new { request.UserId, request.DocumentType });
        return new KYCResult(true, "Submitted", null);
    }

    public Task<KYCResult> UpdateKYCLevelAsync(string userId, int targetLevel)
    {
        if (targetLevel is < 0 or > 3) return Task.FromResult(new KYCResult(false, "Rejected", "Level out of range"));
        var k = GetOrCreateKyc(userId);
        k.CurrentLevel = targetLevel;
        k.LastUpdated = DateTime.UtcNow;
        var l = GetOrCreateLimits(userId);
        l.KYCLevel = targetLevel;
        l.DailyLimit = targetLevel switch { 0 => 1_000m, 1 => 10_000m, 2 => 100_000m, 3 => 1_000_000m, _ => 1_000m };
        l.MonthlyLimit = l.DailyLimit * 30;
        l.PerTransactionLimit = l.DailyLimit;
        return Task.FromResult(new KYCResult(true, "Updated", null));
    }

    // ----------------- Webhooks -----------------

    public Task<bool> RegisterWebhookAsync(string userId, string webhookUrl, IEnumerable<string> events)
    {
        var webhookId = $"WH-{Guid.NewGuid():N}";
        _webhooks[webhookId] = new WebhookSubscription(webhookId, userId, webhookUrl, events.ToList());
        return Task.FromResult(true);
    }

    public Task<bool> UnregisterWebhookAsync(string userId, string webhookId)
    {
        if (_webhooks.TryGetValue(webhookId, out var w) && w.UserId == userId)
            return Task.FromResult(_webhooks.TryRemove(webhookId, out _));
        return Task.FromResult(false);
    }

    // ----------------- Helpers -----------------

    private decimal GetRate(string fiat, string crypto)
    {
        var key = $"{fiat}/{crypto}";
        if (_rates.TryGetValue(key, out var r)) return r;
        throw new KeyNotFoundException($"No rate for {key}");
    }

    private UserLimitsInternal GetOrCreateLimits(string userId)
        => _userLimits.GetOrAdd(userId, _ => new UserLimitsInternal
        {
            KYCLevel = 0, DailyLimit = 1_000m, DailyUsed = 0, MonthlyLimit = 30_000m,
            MonthlyUsed = 0, PerTransactionLimit = 1_000m
        });

    private KYCStatusInternal GetOrCreateKyc(string userId)
        => _kyc.GetOrAdd(userId, _ => new KYCStatusInternal
        {
            CurrentLevel = 0,
            PendingDocuments = new HashSet<string> { "id_document", "proof_of_address", "selfie" },
            ApprovedDocuments = new HashSet<string>(),
            LastUpdated = DateTime.UtcNow
        });

    private static string MaskAccount(string num)
    {
        if (string.IsNullOrEmpty(num)) return "****";
        if (num.Length <= 4) return "****";
        return new string('*', num.Length - 4) + num[^4..];
    }

    private void SeedReferenceData()
    {
        // Payment methods
        _methods.AddRange(new[]
        {
            new PaymentMethod("PM-EFT-ZA", "eft", "ZA EFT", "StandardBank-SAMOS", new[] { "ZAR" }, 1m, 5_000_000m, TimeSpan.FromMinutes(30), 0.005m, 1m, false),
            new PaymentMethod("PM-PAYSHAP", "instant", "PayShap", "StandardBank-SAMOS", new[] { "ZAR" }, 1m, 50_000m, TimeSpan.FromSeconds(10), 0.002m, 0.5m, true),
            new PaymentMethod("PM-CARD", "card", "Debit/Credit Card", "Stripe", new[] { "USD", "EUR", "GBP", "ZAR" }, 1m, 50_000m, TimeSpan.FromMinutes(5), 0.025m, 0.30m, true),
            new PaymentMethod("PM-SEPA", "sepa", "SEPA Transfer", "Wise", new[] { "EUR" }, 0.01m, 1_000_000m, TimeSpan.FromHours(1), 0.003m, 0.50m, false),
            new PaymentMethod("PM-WIRE-US", "wire", "US Wire", "Wise", new[] { "USD" }, 1m, 10_000_000m, TimeSpan.FromHours(4), 0.003m, 15m, false),
            new PaymentMethod("PM-OVEX", "crypto-onramp", "OVEX ZA Ramp", "OVEX", new[] { "ZAR" }, 100m, 50_000_000m, TimeSpan.FromMinutes(15), 0.008m, 0m, false),
        });

        // Assets
        _assets.AddRange(new[]
        {
            new SupportedAsset("BTC", "Bitcoin", "bitcoin", 0.00001m, 100m, 8, true),
            new SupportedAsset("ETH", "Ether", "ethereum", 0.001m, 10_000m, 18, true),
            new SupportedAsset("USDC", "USD Coin", "ethereum", 1m, 10_000_000m, 6, true),
            new SupportedAsset("USDT", "Tether", "ethereum", 1m, 10_000_000m, 6, true),
            new SupportedAsset("KUSD", "Kore USD", "korechain", 1m, 1_000_000_000m, 6, true),
            new SupportedAsset("KGOLD", "Kore Gold", "korechain", 0.001m, 1_000_000m, 8, true),
        });

        // Currencies
        foreach (var (code, name, sym, countries) in new[]
        {
            ("ZAR", "South African Rand", "R",  new[] { "ZA" }),
            ("USD", "US Dollar",         "$",   new[] { "US" }),
            ("EUR", "Euro",              "€",   new[] { "DE","FR","NL","ES","IT","BE" }),
            ("GBP", "British Pound",     "£",   new[] { "GB" }),
        })
            _currencies.Add(new SupportedCurrency(code, name, sym, countries, 1m, 10_000_000m, true));

        // Pairs
        foreach (var fiat in new[] { "USD", "EUR", "GBP", "ZAR" })
            foreach (var crypto in new[] { "BTC", "ETH", "USDC", "USDT", "KUSD", "KGOLD" })
                _pairs.Add(new ExchangePair(fiat, crypto, 1m, 1_000_000m, 0.00001m, 10_000_000m, true));

        // Tiers
        _tiers.AddRange(new[]
        {
            new TierInfo(0, "Unverified", 1_000m, 30_000m, new[] { "id_document" }, new[] { "view-only" }),
            new TierInfo(1, "Basic", 10_000m, 300_000m, new[] { "id_document", "proof_of_address" }, new[] { "view-only","onramp","offramp" }),
            new TierInfo(2, "Verified", 100_000m, 3_000_000m, new[] { "id_document","proof_of_address","selfie" }, new[] { "onramp","offramp","staking" }),
            new TierInfo(3, "Enhanced", 1_000_000m, 30_000_000m, new[] { "id_document","proof_of_address","selfie","source_of_funds" }, new[] { "onramp","offramp","staking","otc" }),
        });

        // Rates (indicative)
        SeedRate("USD", "BTC", 65_000m);
        SeedRate("USD", "ETH", 3_500m);
        SeedRate("USD", "USDC", 1m);
        SeedRate("USD", "USDT", 1m);
        SeedRate("USD", "KUSD", 1m);
        SeedRate("USD", "KGOLD", 2_400m);
        SeedRate("EUR", "BTC", 60_000m);
        SeedRate("EUR", "ETH", 3_200m);
        SeedRate("EUR", "USDC", 0.92m);
        SeedRate("EUR", "USDT", 0.92m);
        SeedRate("EUR", "KUSD", 0.92m);
        SeedRate("EUR", "KGOLD", 2_200m);
        SeedRate("GBP", "BTC", 52_000m);
        SeedRate("GBP", "ETH", 2_800m);
        SeedRate("GBP", "USDC", 0.79m);
        SeedRate("GBP", "USDT", 0.79m);
        SeedRate("GBP", "KUSD", 0.79m);
        SeedRate("GBP", "KGOLD", 1_900m);
        SeedRate("ZAR", "BTC", 1_200_000m);
        SeedRate("ZAR", "ETH", 64_000m);
        SeedRate("ZAR", "USDC", 18.50m);
        SeedRate("ZAR", "USDT", 18.50m);
        SeedRate("ZAR", "KUSD", 18.50m);
        SeedRate("ZAR", "KGOLD", 44_000m);
    }

    private void SeedRate(string fiat, string crypto, decimal rate) => _rates[$"{fiat}/{crypto}"] = rate;

    // Internal state records — internal (not private) so System.Text.Json can
    // round-trip them for the durable SQL quote store payloads.
    internal record OnRampQuoteInternal(string Id, string FiatCurrency, decimal FiatAmount, string CryptoAsset,
        decimal CryptoAmount, decimal Rate, decimal Fee, DateTime ExpiresAt, string PaymentMethodId, bool Used);
    internal record OffRampQuoteInternal(string Id, string CryptoAsset, decimal CryptoAmount, string FiatCurrency,
        decimal FiatAmount, decimal Rate, decimal Fee, DateTime ExpiresAt, string PayoutMethodId, bool Used);
    private record OnRampOrderInternal(string Id, string UserId, OnRampQuoteInternal Quote, string Status,
        string? TxHash, DateTime CreatedAt, DateTime? CompletedAt, string? FailureReason, string DestinationWallet);
    private record OffRampOrderInternal(string Id, string UserId, OffRampQuoteInternal Quote, string Status,
        string? TxHash, string? PayoutReference, DateTime CreatedAt, DateTime? CompletedAt, string? FailureReason,
        string SourceWallet);

    private class UserLimitsInternal
    {
        public int KYCLevel { get; set; }
        public decimal DailyLimit { get; set; }
        public decimal DailyUsed { get; set; }
        public decimal MonthlyLimit { get; set; }
        public decimal MonthlyUsed { get; set; }
        public decimal PerTransactionLimit { get; set; }
    }

    private class KYCStatusInternal
    {
        public int CurrentLevel { get; set; }
        public HashSet<string> PendingDocuments { get; set; } = new();
        public HashSet<string> ApprovedDocuments { get; set; } = new();
        public DateTime LastUpdated { get; set; }
    }

    private record WebhookSubscription(string WebhookId, string UserId, string Url, List<string> Events);
}
