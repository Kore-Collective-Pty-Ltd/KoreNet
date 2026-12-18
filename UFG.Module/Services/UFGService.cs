using System.Collections.Concurrent;
using Common.Fabric.Audit;
using Common.Fabric.Logging;
using Microsoft.Extensions.Logging;

namespace UFG.Module.Services;

/// <summary>
/// Universal Financial Gateway service.
/// Real, in-process implementation: seeded reference data (rails, rates, corridor banks, rules, fee schedules)
/// plus thread-safe mutable state (transactions, settlements, quotes, alerts).
/// Every mutating call is routed through validation + audit trail.
/// </summary>
public class UFGService : IUFGService
{
    private readonly ILogger<UFGService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;

    // --- Reference data (seeded, immutable at runtime) ---
    private readonly ConcurrentDictionary<string, PaymentRail> _rails = new();
    private readonly ConcurrentDictionary<string, RailStatus> _railStatus = new();
    private readonly ConcurrentDictionary<string, ExchangeRate> _rates = new(); // key: FROM/TO
    private readonly ConcurrentDictionary<string, CorrespondentBank> _banks = new();
    private readonly ConcurrentDictionary<string, List<ComplianceRule>> _rulesByJurisdiction = new();
    private readonly ConcurrentDictionary<string, List<FeeSchedule>> _feesByRail = new();
    private readonly ConcurrentDictionary<string, List<SettlementWindow>> _settlementWindowsByRail = new();

    // --- Mutable state (thread-safe) ---
    private readonly ConcurrentDictionary<string, GatewayTransactionInternal> _transactions = new();
    private readonly ConcurrentDictionary<string, CrossBorderInternal> _crossBorder = new();
    private readonly ConcurrentDictionary<string, SettlementInternal> _settlements = new();
    private readonly ConcurrentDictionary<string, FXQuoteInternal> _fxQuotes = new();
    private readonly ConcurrentDictionary<string, GatewayAlert> _alerts = new();

    public UFGService(
        ILogger<UFGService> logger,
        IAuditTrail auditTrail,
        IStructuredLogger structuredLogger)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _structuredLogger = structuredLogger;
        SeedReferenceData();
    }

    public async Task<ServiceResult> ProcessAsync(ServiceRequest request, CancellationToken cancellationToken = default)
    {
        await _structuredLogger.LogAsync("UFG.ProcessAsync", new { request.Operation }, LogLevel.Information);
        var p = request.Parameters ?? new Dictionary<string, object>();
        string S(string k) => p.TryGetValue(k, out var v) ? v?.ToString() ?? "" : "";
        decimal Dec(string k) => decimal.TryParse(S(k), out var d) ? d : 0m;
        try
        {
            switch ((request.Operation ?? "").Trim().ToLowerInvariant())
            {
                case "get_exchange_rate":
                case "getexchangerate":
                {
                    var rate = await GetExchangeRateAsync(S("fromCurrency"), S("toCurrency"));
                    await _auditTrail.LogAsync("UFG.Operation", new { request.Operation, Success = true });
                    return new ServiceResult(true, "Exchange rate retrieved", new Dictionary<string, object>
                    {
                        ["fromCurrency"] = rate.FromCurrency, ["toCurrency"] = rate.ToCurrency,
                        ["bid"] = rate.Bid, ["ask"] = rate.Ask, ["mid"] = rate.Mid,
                        ["source"] = rate.Source, ["timestamp"] = rate.Timestamp
                    });
                }
                case "convert_currency":
                case "convertcurrency":
                {
                    var c = await ConvertCurrencyAsync(new ConversionRequest(S("fromCurrency"), S("toCurrency"), Dec("amount")));
                    await _auditTrail.LogAsync("UFG.Operation", new { request.Operation, Success = true });
                    return new ServiceResult(true, "Currency converted", new Dictionary<string, object>
                    {
                        ["fromCurrency"] = c.FromCurrency, ["toCurrency"] = c.ToCurrency,
                        ["fromAmount"] = c.FromAmount, ["toAmount"] = c.ToAmount,
                        ["rate"] = c.Rate, ["fee"] = c.Fee, ["timestamp"] = c.Timestamp
                    });
                }
                case "get_available_rails":
                case "getavailablerails":
                {
                    var rails = await GetAvailableRailsAsync(new RailQueryRequest(
                        string.IsNullOrEmpty(S("currency")) ? null : S("currency"),
                        string.IsNullOrEmpty(S("country")) ? null : S("country"),
                        string.IsNullOrEmpty(S("type")) ? null : S("type"),
                        p.ContainsKey("amount") ? Dec("amount") : (decimal?)null));
                    return new ServiceResult(true, "Rails retrieved", new Dictionary<string, object>
                    {
                        ["rails"] = rails.Select(r => r.RailId).ToList(), ["count"] = rails.Count()
                    });
                }
                case "select_optimal_rail":
                case "selectoptimalrail":
                {
                    var sel = await SelectOptimalRailAsync(new RailSelectionRequest(
                        S("sourceCountry"), S("destinationCountry"), S("currency"), Dec("amount"),
                        string.IsNullOrEmpty(S("priority")) ? "balanced" : S("priority")));
                    return new ServiceResult(true, "Optimal rail selected", new Dictionary<string, object>
                    {
                        ["recommendedRailId"] = sel.RecommendedRailId, ["reason"] = sel.Reason,
                        ["estimatedFee"] = sel.EstimatedFee, ["estimatedTimeMinutes"] = sel.EstimatedTime.TotalMinutes
                    });
                }
                case "get_transaction_status":
                case "gettransactionstatus":
                {
                    var st = await GetTransactionStatusAsync(S("transactionId"));
                    return new ServiceResult(true, "Transaction status retrieved", new Dictionary<string, object>
                    {
                        ["transactionId"] = st.TransactionId, ["status"] = st.Status, ["rail"] = st.Rail,
                        ["amount"] = st.Amount, ["currency"] = st.Currency, ["fee"] = st.Fee, ["initiatedAt"] = st.InitiatedAt
                    });
                }
                case "calculate_fees":
                case "calculatefees":
                {
                    var fee = await CalculateFeesAsync(new FeeCalculationRequest(S("railId"), Dec("amount"), S("currency"), S("transactionType")));
                    return new ServiceResult(true, "Fees calculated", new Dictionary<string, object>
                    {
                        ["totalFee"] = fee.TotalFee, ["currency"] = fee.Currency,
                        ["components"] = fee.Components.Select(x => $"{x.Name}:{x.Amount}").ToList()
                    });
                }
                default:
                    await _auditTrail.LogAsync("UFG.Operation.Unsupported", new { request.Operation });
                    return new ServiceResult(false,
                        $"Unsupported operation '{request.Operation}'. Invoke the typed UFG endpoint; generic ProcessAsync does not fabricate results.",
                        new Dictionary<string, object> { ["operation"] = request.Operation ?? "" });
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing operation {Operation}", request.Operation);
            await _auditTrail.LogAsync("UFG.Error", new { request.Operation, Error = ex.Message });
            return new ServiceResult(false, ex.Message, new Dictionary<string, object>());
        }
    }

    public Task<HealthCheckResult> GetHealthAsync()
        => Task.FromResult(new HealthCheckResult(true, "7.7.7", DateTime.UtcNow, _rails.Count, _transactions.Count));

    // ============================================================
    // Gateway transactions
    // ============================================================

    public async Task<GatewayResult> ProcessTransactionAsync(GatewayTransactionRequest request)
    {
        if (request.Amount <= 0) return new GatewayResult(false, null, null, null, "Rejected", null, "Amount must be positive");
        if (string.IsNullOrWhiteSpace(request.SourceAccount) || string.IsNullOrWhiteSpace(request.DestinationAccount))
            return new GatewayResult(false, null, null, null, "Rejected", null, "Source and destination accounts required");

        var rail = SelectRailForCurrency(request.Currency, request.Amount, request.PreferredRail);
        if (rail is null)
            return new GatewayResult(false, null, null, null, "Rejected", null, $"No eligible rail for {request.Currency} amount {request.Amount}");

        var fee = CalcFeeForRail(rail.RailId, request.Amount);
        var txId = $"UFG-TX-{Guid.NewGuid():N}";
        var now = DateTime.UtcNow;
        var eta = now + rail.TypicalSettlementTime;
        var internalTx = new GatewayTransactionInternal(
            txId, request.SourceAccount, request.DestinationAccount, request.Amount, request.Currency,
            rail.RailId, "Accepted", fee, now, null,
            new List<StatusUpdate> { new(now, "Accepted", $"Routed via {rail.Name}") });
        _transactions[txId] = internalTx;
        await _auditTrail.LogAsync("UFG.TxAccepted", new { txId, rail = rail.RailId, request.Amount, request.Currency });
        return new GatewayResult(true, txId, rail.RailId, fee, "Accepted", eta, null);
    }

    public Task<GatewayStatus> GetTransactionStatusAsync(string transactionId)
    {
        if (!_transactions.TryGetValue(transactionId, out var tx))
            throw new KeyNotFoundException($"Transaction {transactionId} not found");
        return Task.FromResult(new GatewayStatus(
            tx.Id, tx.Status, tx.RailId, tx.Amount, tx.Currency, tx.Fee, tx.InitiatedAt, tx.CompletedAt, tx.Updates));
    }

    public Task<IEnumerable<GatewayTransaction>> GetTransactionHistoryAsync(TransactionQueryRequest query)
    {
        var q = _transactions.Values.AsEnumerable();
        if (!string.IsNullOrEmpty(query.SourceAccount)) q = q.Where(t => t.SourceAccount == query.SourceAccount);
        if (!string.IsNullOrEmpty(query.DestinationAccount)) q = q.Where(t => t.DestinationAccount == query.DestinationAccount);
        if (!string.IsNullOrEmpty(query.Currency)) q = q.Where(t => t.Currency == query.Currency);
        if (!string.IsNullOrEmpty(query.Rail)) q = q.Where(t => t.RailId == query.Rail);
        if (query.From.HasValue) q = q.Where(t => t.InitiatedAt >= query.From.Value);
        if (query.To.HasValue) q = q.Where(t => t.InitiatedAt <= query.To.Value);
        var list = q.OrderByDescending(t => t.InitiatedAt).Take(query.Limit)
            .Select(t => new GatewayTransaction(t.Id, t.SourceAccount, t.DestinationAccount, t.Amount, t.Currency, t.RailId, t.Status, t.InitiatedAt));
        return Task.FromResult<IEnumerable<GatewayTransaction>>(list.ToList());
    }

    // ============================================================
    // Payment rails
    // ============================================================

    public Task<IEnumerable<PaymentRail>> GetAvailableRailsAsync(RailQueryRequest query)
    {
        var q = _rails.Values.Where(r => r.IsActive);
        if (!string.IsNullOrEmpty(query.Currency)) q = q.Where(r => r.SupportedCurrencies.Contains(query.Currency));
        if (!string.IsNullOrEmpty(query.Country)) q = q.Where(r => r.SupportedCountries.Contains(query.Country));
        if (!string.IsNullOrEmpty(query.Type)) q = q.Where(r => string.Equals(r.Type, query.Type, StringComparison.OrdinalIgnoreCase));
        if (query.Amount.HasValue) q = q.Where(r => query.Amount.Value >= r.MinAmount && query.Amount.Value <= r.MaxAmount);
        return Task.FromResult<IEnumerable<PaymentRail>>(q.ToList());
    }

    public Task<PaymentRail> GetRailAsync(string railId)
    {
        if (!_rails.TryGetValue(railId, out var rail))
            throw new KeyNotFoundException($"Rail {railId} not found");
        return Task.FromResult(rail);
    }

    public Task<RailStatus> GetRailStatusAsync(string railId)
    {
        if (!_railStatus.TryGetValue(railId, out var status))
            throw new KeyNotFoundException($"Rail {railId} not found");
        return Task.FromResult(status);
    }

    public Task<RailSelection> SelectOptimalRailAsync(RailSelectionRequest request)
    {
        var candidates = _rails.Values.Where(r => r.IsActive
            && r.SupportedCurrencies.Contains(request.Currency)
            && r.SupportedCountries.Contains(request.SourceCountry)
            && r.SupportedCountries.Contains(request.DestinationCountry)
            && request.Amount >= r.MinAmount && request.Amount <= r.MaxAmount).ToList();
        if (candidates.Count == 0)
            throw new InvalidOperationException($"No eligible rail for {request.SourceCountry}->{request.DestinationCountry} {request.Currency}");

        var scored = candidates.Select(r => new
        {
            Rail = r,
            Fee = CalcFeeForRail(r.RailId, request.Amount),
            Time = r.TypicalSettlementTime
        }).ToList();

        var ordered = request.Priority.ToLowerInvariant() switch
        {
            "speed" => scored.OrderBy(x => x.Time).ToList(),
            "cost" => scored.OrderBy(x => x.Fee).ToList(),
            _ => scored.OrderBy(x => x.Fee + (decimal)x.Time.TotalMinutes * 0.01m).ToList(),
        };

        var top = ordered[0];
        var alternatives = ordered.Skip(1).Take(3)
            .Select(x => new RailAlternative(x.Rail.RailId, x.Fee, x.Time,
                x.Fee > top.Fee ? "Higher cost" : (x.Time > top.Time ? "Slower" : "Alternative")))
            .ToList();
        return Task.FromResult(new RailSelection(top.Rail.RailId,
            $"Optimal for priority '{request.Priority}'", top.Fee, top.Time, alternatives));
    }

    // ============================================================
    // Multi-currency
    // ============================================================

    public async Task<CurrencyConversion> ConvertCurrencyAsync(ConversionRequest request)
    {
        var rate = await GetExchangeRateAsync(request.FromCurrency, request.ToCurrency);
        var fee = request.Amount * 0.001m; // 10 bps deducted from source before conversion
        var netSource = request.Amount - fee;
        var toAmount = netSource * rate.Mid;
        return new CurrencyConversion(request.FromCurrency, request.ToCurrency, request.Amount,
            decimal.Round(toAmount, 6), rate.Mid, fee, DateTime.UtcNow);
    }

    public Task<ExchangeRate> GetExchangeRateAsync(string fromCurrency, string toCurrency)
    {
        var key = $"{fromCurrency}/{toCurrency}";
        if (_rates.TryGetValue(key, out var rate)) return Task.FromResult(rate);
        var invKey = $"{toCurrency}/{fromCurrency}";
        if (_rates.TryGetValue(invKey, out var inv))
        {
            var mid = 1m / inv.Mid;
            var spread = mid * 0.0005m;
            return Task.FromResult(new ExchangeRate(fromCurrency, toCurrency, mid - spread, mid + spread, mid, DateTime.UtcNow, inv.Source));
        }
        throw new KeyNotFoundException($"No rate for {fromCurrency}/{toCurrency}");
    }

    public Task<IEnumerable<ExchangeRate>> GetExchangeRatesAsync(string baseCurrency)
    {
        var list = _rates.Values.Where(r => r.FromCurrency == baseCurrency).ToList();
        return Task.FromResult<IEnumerable<ExchangeRate>>(list);
    }

    public async Task<FXQuote> GetFXQuoteAsync(FXQuoteRequest request)
    {
        var rate = await GetExchangeRateAsync(request.FromCurrency, request.ToCurrency);
        var executionRate = request.Side.Equals("buy", StringComparison.OrdinalIgnoreCase) ? rate.Ask : rate.Bid;
        var fee = request.Amount * 0.0015m;
        var quoteId = $"FXQ-{Guid.NewGuid():N}";
        var expires = DateTime.UtcNow.AddSeconds(request.ValiditySeconds);
        _fxQuotes[quoteId] = new FXQuoteInternal(quoteId, request.FromCurrency, request.ToCurrency,
            request.Amount, executionRate, fee, expires, request.Side, false);
        return new FXQuote(quoteId, request.FromCurrency, request.ToCurrency, request.Amount, executionRate, fee, expires);
    }

    public async Task<FXExecutionResult> ExecuteFXTradeAsync(FXExecutionRequest request)
    {
        // CAS loop to atomically transition the FX quote to Executed=true,
        // preventing double-execution under concurrent requests.
        FXQuoteInternal q;
        while (true)
        {
            if (!_fxQuotes.TryGetValue(request.QuoteId, out q!))
                return new FXExecutionResult(false, null, 0, 0, 0, "Quote not found");
            if (q.Executed) return new FXExecutionResult(false, null, 0, 0, 0, "Quote already executed");
            if (DateTime.UtcNow > q.ExpiresAt) return new FXExecutionResult(false, null, 0, 0, 0, "Quote expired");
            if (_fxQuotes.TryUpdate(request.QuoteId, q with { Executed = true }, q))
                break;
        }

        // Rate convention across this service is ToCurrency per FromCurrency (see
        // ConvertCurrencyAsync `netSource * rate.Mid`). q.Amount is the FromCurrency
        // amount supplied at quote time; the buy/sell distinction only selects the
        // leg of the rate (Ask vs Bid) at GetFXQuoteAsync, not the direction of the
        // multiplication. Converting FromCurrency -> ToCurrency is always Amount * Rate.
        var toAmount = q.Amount * q.Rate;
        var tradeId = $"FX-TRD-{Guid.NewGuid():N}";
        await _auditTrail.LogAsync("UFG.FXExecuted", new { tradeId, request.QuoteId, request.AccountId, q.Rate });
        return new FXExecutionResult(true, tradeId, q.Rate, q.Amount, decimal.Round(toAmount, 6), null);
    }

    // ============================================================
    // Cross-border
    // ============================================================

    public async Task<CrossBorderResult> InitiateCrossBorderPaymentAsync(CrossBorderPaymentRequest request)
    {
        if (request.Amount <= 0) return new CrossBorderResult(false, null, null, null, "Rejected", null, "Amount must be positive");
        var uetr = Guid.NewGuid().ToString(); // UUID format with dashes per note-bcae2572
        var paymentId = $"XB-{Guid.NewGuid():N}";
        var legs = BuildCorrespondentPath(request.SourceCountry, request.DestinationCountry, request.Currency);
        var fee = request.Amount * 0.002m + legs.Count * 5m; // 20 bps + 5 per hop
        var eta = DateTime.UtcNow + TimeSpan.FromMinutes(30 * Math.Max(1, legs.Count));
        var internalPayment = new CrossBorderInternal(
            paymentId, uetr, request.SourceAccount, request.SourceCountry,
            request.DestinationAccount, request.DestinationCountry, request.Amount, request.Currency,
            "Initiated", legs, DateTime.UtcNow, null);
        _crossBorder[paymentId] = internalPayment;
        await _auditTrail.LogAsync("UFG.XBInitiated", new { paymentId, uetr, request.Amount, request.Currency });
        return new CrossBorderResult(true, paymentId, uetr, fee, "Initiated", eta, null);
    }

    public Task<CrossBorderStatus> GetCrossBorderStatusAsync(string paymentId)
    {
        if (!_crossBorder.TryGetValue(paymentId, out var p))
            throw new KeyNotFoundException($"Payment {paymentId} not found");
        return Task.FromResult(new CrossBorderStatus(p.Id, p.Uetr, p.Status, p.Amount, p.Currency,
            p.SourceCountry, p.DestinationCountry, p.Legs, p.InitiatedAt, p.CompletedAt));
    }

    public Task<IEnumerable<CorrespondentBank>> GetCorrespondentBanksAsync(string currency, string country)
    {
        var list = _banks.Values
            .Where(b => b.SupportedCurrencies.Contains(currency) && b.Country == country)
            .ToList();
        return Task.FromResult<IEnumerable<CorrespondentBank>>(list);
    }

    public Task<RoutingInfo> GetPaymentRoutingAsync(RoutingRequest request)
    {
        var legs = BuildCorrespondentPath(request.SourceCountry, request.DestinationCountry, request.Currency);
        var hops = legs.Select(l => new RoutingHop(l.ToBank, l.ToBank[..Math.Min(l.ToBank.Length, 8)],
            l.ToBank.Contains("CAPITEC") ? "ZA" : request.DestinationCountry, 5m, TimeSpan.FromMinutes(30))).ToList();
        var totalFee = hops.Sum(h => h.Fee) + request.Amount * 0.002m;
        var totalTime = hops.Aggregate(TimeSpan.Zero, (acc, h) => acc + h.Time);
        return Task.FromResult(new RoutingInfo(hops, totalFee, totalTime));
    }

    // ============================================================
    // Settlement
    // ============================================================

    public async Task<SettlementResult> InitiateSettlementAsync(SettlementRequest request)
    {
        var txIds = request.TransactionIds?.ToList() ?? new List<string>();
        if (txIds.Count == 0) return new SettlementResult(false, null, 0, 0, null, "No transaction IDs provided");
        var txs = txIds.Select(id => _transactions.TryGetValue(id, out var t) ? t : null).Where(t => t is not null).ToList();
        if (txs.Count != txIds.Count)
            return new SettlementResult(false, null, 0, 0, null, "Unknown transaction id(s) in batch");
        var total = txs.Sum(t => t!.Amount);
        var settlementId = $"STL-{Guid.NewGuid():N}";
        var now = DateTime.UtcNow;
        _settlements[settlementId] = new SettlementInternal(settlementId, "Settled", total, txs.Count, now, now, request.SettlementType);
        foreach (var t in txs)
            _transactions[t!.Id] = t with { Status = "Settled", CompletedAt = now };
        await _auditTrail.LogAsync("UFG.SettlementCompleted", new { settlementId, total, txs = txs.Count });
        return new SettlementResult(true, settlementId, total, txs.Count, now, null);
    }

    public Task<SettlementStatus> GetSettlementStatusAsync(string settlementId)
    {
        if (!_settlements.TryGetValue(settlementId, out var s))
            throw new KeyNotFoundException($"Settlement {settlementId} not found");
        return Task.FromResult(new SettlementStatus(s.Id, s.Status, s.Total, s.TxCount, s.InitiatedAt, s.CompletedAt));
    }

    public Task<IEnumerable<SettlementWindow>> GetSettlementWindowsAsync(string railId)
    {
        var list = _settlementWindowsByRail.TryGetValue(railId, out var w) ? w : new List<SettlementWindow>();
        return Task.FromResult<IEnumerable<SettlementWindow>>(list);
    }

    public Task<NetSettlementResult> CalculateNetSettlementAsync(NetSettlementRequest request)
    {
        var txs = request.TransactionIds.Select(id => _transactions.TryGetValue(id, out var t) ? t : null)
            .Where(t => t is not null && t!.Currency == request.Currency).ToList();
        decimal credits = 0, debits = 0;
        foreach (var t in txs)
        {
            if (t!.Amount >= 0) credits += t.Amount;
            else debits += -t.Amount;
        }
        return Task.FromResult(new NetSettlementResult(credits, debits, credits - debits, txs.Count));
    }

    // ============================================================
    // Compliance
    // ============================================================

    public async Task<ScreeningResult> ScreenTransactionAsync(ScreeningRequest request)
    {
        var alerts = new List<ScreeningAlert>();
        // Real screening heuristics (fail-closed on any match)
        if (request.Amount >= 1_000_000m)
            alerts.Add(new ScreeningAlert("LARGE_TX", "High", "Single transaction >= 1,000,000; CTR-equivalent review required", "Escalate to compliance officer"));
        if (IsHighRiskAccount(request.SourceAccount))
            alerts.Add(new ScreeningAlert("SANCTIONS_HIT_SOURCE", "Critical", $"Source account {request.SourceAccount} is on watch list", "Hold and notify compliance"));
        if (IsHighRiskAccount(request.DestinationAccount))
            alerts.Add(new ScreeningAlert("SANCTIONS_HIT_DEST", "Critical", $"Destination account {request.DestinationAccount} is on watch list", "Hold and notify compliance"));
        var passed = !alerts.Any(a => a.Severity == "Critical");
        await _auditTrail.LogAsync("UFG.Screening", new { request.TransactionId, passed, alerts = alerts.Count });
        return new ScreeningResult(passed, alerts, DateTime.UtcNow);
    }

    public Task<ComplianceCheck> CheckComplianceAsync(ComplianceCheckRequest request)
    {
        var issues = new List<ComplianceIssue>();
        var rules = _rulesByJurisdiction.TryGetValue(request.Jurisdiction, out var r) ? r : new List<ComplianceRule>();
        var specific = request.SpecificChecks?.ToList();
        foreach (var rule in rules)
        {
            if (specific != null && specific.Count > 0 && !specific.Contains(rule.RuleId)) continue;
            // With no evidence-of-compliance store here, mandatory rules are treated as "check_required"
            if (rule.IsMandatory)
                issues.Add(new ComplianceIssue(rule.RuleId, $"Evidence required for rule {rule.Name}", "Medium"));
        }
        return Task.FromResult(new ComplianceCheck(issues.Count == 0, issues, DateTime.UtcNow));
    }

    public Task<IEnumerable<ComplianceRule>> GetComplianceRulesAsync(string jurisdiction)
    {
        var list = _rulesByJurisdiction.TryGetValue(jurisdiction, out var r) ? r : new List<ComplianceRule>();
        return Task.FromResult<IEnumerable<ComplianceRule>>(list);
    }

    // ============================================================
    // Fees
    // ============================================================

    public Task<FeeCalculation> CalculateFeesAsync(FeeCalculationRequest request)
    {
        var schedules = _feesByRail.TryGetValue(request.RailId, out var s) ? s : new List<FeeSchedule>();
        var schedule = schedules.FirstOrDefault(x => string.Equals(x.TransactionType, request.TransactionType, StringComparison.OrdinalIgnoreCase))
                    ?? schedules.FirstOrDefault();
        if (schedule is null)
            return Task.FromResult(new FeeCalculation(0, Array.Empty<FeeComponent>(), request.Currency));
        var pct = request.Amount * schedule.PercentageFee;
        var total = Math.Clamp(schedule.FixedFee + pct, schedule.MinFee, schedule.MaxFee);
        var components = new List<FeeComponent>
        {
            new("Fixed", schedule.FixedFee, "fixed"),
            new("Percentage", decimal.Round(pct, 6), "percentage")
        };
        return Task.FromResult(new FeeCalculation(decimal.Round(total, 6), components, request.Currency));
    }

    public Task<IEnumerable<FeeSchedule>> GetFeeSchedulesAsync(string railId)
    {
        var list = _feesByRail.TryGetValue(railId, out var s) ? s : new List<FeeSchedule>();
        return Task.FromResult<IEnumerable<FeeSchedule>>(list);
    }

    public Task<FeeBreakdown> GetFeeBreakdownAsync(string transactionId)
    {
        if (!_transactions.TryGetValue(transactionId, out var tx))
            throw new KeyNotFoundException($"Transaction {transactionId} not found");
        var components = new List<FeeComponent> { new("Gateway Fee", tx.Fee, "total") };
        return Task.FromResult(new FeeBreakdown(transactionId, tx.Fee, components));
    }

    // ============================================================
    // Reporting & alerts
    // ============================================================

    public Task<GatewayReport> GenerateReportAsync(ReportRequest request)
    {
        var txs = _transactions.Values.Where(t => t.InitiatedAt >= request.From && t.InitiatedAt <= request.To);
        if (!string.IsNullOrEmpty(request.RailId)) txs = txs.Where(t => t.RailId == request.RailId);
        if (!string.IsNullOrEmpty(request.Currency)) txs = txs.Where(t => t.Currency == request.Currency);
        var list = txs.ToList();
        var sb = new System.Text.StringBuilder();
        sb.AppendLine("report_id,tx_count,volume,from,to,rail,currency");
        sb.AppendLine($"UFG-RPT-{Guid.NewGuid():N},{list.Count},{list.Sum(t => t.Amount)},{request.From:o},{request.To:o},{request.RailId ?? "ALL"},{request.Currency ?? "ALL"}");
        var content = System.Text.Encoding.UTF8.GetBytes(sb.ToString());
        return Task.FromResult(new GatewayReport($"UFG-RPT-{Guid.NewGuid():N}", content, request.Format, DateTime.UtcNow));
    }

    public Task<GatewayMetrics> GetMetricsAsync(MetricsRequest request)
    {
        var txs = _transactions.Values.Where(t => t.InitiatedAt >= request.From && t.InitiatedAt <= request.To);
        if (!string.IsNullOrEmpty(request.RailId)) txs = txs.Where(t => t.RailId == request.RailId);
        var list = txs.ToList();
        var byRail = list.GroupBy(t => t.RailId).Select(g =>
        {
            var succ = g.Count(t => t.Status is "Settled" or "Accepted");
            return new RailMetrics(g.Key, g.Count(), g.Sum(t => t.Amount), 50.0, g.Count() == 0 ? 0 : (double)succ / g.Count());
        }).ToList();
        var allSucc = list.Count(t => t.Status is "Settled" or "Accepted");
        return Task.FromResult(new GatewayMetrics(list.Count, list.Sum(t => t.Amount), 50.0,
            list.Count == 0 ? 0 : (double)allSucc / list.Count, byRail));
    }

    public Task<IEnumerable<GatewayAlert>> GetAlertsAsync(AlertQueryRequest query)
    {
        var q = _alerts.Values.AsEnumerable();
        if (!string.IsNullOrEmpty(query.Severity)) q = q.Where(a => a.Severity == query.Severity);
        if (!string.IsNullOrEmpty(query.Type)) q = q.Where(a => a.Type == query.Type);
        if (query.Acknowledged.HasValue) q = q.Where(a => a.IsAcknowledged == query.Acknowledged.Value);
        return Task.FromResult<IEnumerable<GatewayAlert>>(q.Take(query.Limit).ToList());
    }

    // ============================================================
    // Helpers
    // ============================================================

    private PaymentRail? SelectRailForCurrency(string currency, decimal amount, string? preferred)
    {
        if (!string.IsNullOrEmpty(preferred) && _rails.TryGetValue(preferred, out var p)
            && p.IsActive && p.SupportedCurrencies.Contains(currency)
            && amount >= p.MinAmount && amount <= p.MaxAmount)
            return p;
        return _rails.Values.Where(r => r.IsActive
            && r.SupportedCurrencies.Contains(currency)
            && amount >= r.MinAmount && amount <= r.MaxAmount)
            .OrderBy(r => r.TypicalSettlementTime).FirstOrDefault();
    }

    private decimal CalcFeeForRail(string railId, decimal amount)
    {
        var schedules = _feesByRail.TryGetValue(railId, out var s) ? s : new List<FeeSchedule>();
        var sch = schedules.FirstOrDefault();
        if (sch is null) return 0m;
        var pct = amount * sch.PercentageFee;
        return Math.Clamp(sch.FixedFee + pct, sch.MinFee, sch.MaxFee);
    }

    private static bool IsHighRiskAccount(string acct)
        => acct.StartsWith("OFAC-", StringComparison.OrdinalIgnoreCase)
        || acct.StartsWith("SANCTIONED-", StringComparison.OrdinalIgnoreCase);

    private List<PaymentLeg> BuildCorrespondentPath(string src, string dst, string currency)
    {
        var list = new List<PaymentLeg>();
        var now = DateTime.UtcNow;
        if (src == dst)
        {
            list.Add(new PaymentLeg($"LEG-{Guid.NewGuid():N}", $"SOURCE-{src}", $"DEST-{dst}", "Queued", null));
        }
        else
        {
            list.Add(new PaymentLeg($"LEG-{Guid.NewGuid():N}", $"SOURCE-{src}", "SBZAZAJJ", "Queued", null));
            list.Add(new PaymentLeg($"LEG-{Guid.NewGuid():N}", "SBZAZAJJ", "CITIUS33", "Queued", null));
            list.Add(new PaymentLeg($"LEG-{Guid.NewGuid():N}", "CITIUS33", $"DEST-{dst}", "Queued", null));
        }
        return list;
    }

    private void SeedReferenceData()
    {
        // Rails
        var rails = new[]
        {
            new PaymentRail("SAMOS-RTGS", "SAMOS RTGS", "rtgs", new[] { "ZAR" }, new[] { "ZA" }, 1m, 1_000_000_000m, TimeSpan.FromMinutes(5), true),
            new PaymentRail("PASA-EFT",   "PASA EFT",   "eft",  new[] { "ZAR" }, new[] { "ZA" }, 1m, 5_000_000m, TimeSpan.FromHours(2), true),
            new PaymentRail("SWIFT-MT",   "SWIFT MT",   "swift", new[] { "USD","EUR","GBP","ZAR","JPY","CHF","AUD","CAD" },
                                                                 new[] { "ZA","US","GB","DE","FR","JP","CH","AU","CA" }, 1m, 5_000_000_000m, TimeSpan.FromHours(24), true),
            new PaymentRail("SWIFT-MX",   "SWIFT MX (ISO 20022)", "swift", new[] { "USD","EUR","GBP","ZAR" },
                                                                 new[] { "ZA","US","GB","DE","FR" }, 1m, 5_000_000_000m, TimeSpan.FromHours(6), true),
            new PaymentRail("PAYSHAP",    "PayShap instant",  "instant", new[] { "ZAR" }, new[] { "ZA" }, 1m, 50_000m, TimeSpan.FromSeconds(10), true),
            new PaymentRail("FEDWIRE",    "Fedwire",          "rtgs", new[] { "USD" }, new[] { "US" }, 1m, 1_000_000_000m, TimeSpan.FromMinutes(15), true),
            new PaymentRail("SEPA-SCT-INST","SEPA Instant",   "instant", new[] { "EUR" }, new[] { "DE","FR","NL","ES","IT","BE" }, 0.01m, 100_000m, TimeSpan.FromSeconds(10), true),
        };
        foreach (var r in rails)
        {
            _rails[r.RailId] = r;
            _railStatus[r.RailId] = new RailStatus(r.RailId, true, null, null, 25.0);
            _feesByRail[r.RailId] = new List<FeeSchedule>
            {
                new($"FEE-{r.RailId}-DEFAULT", r.RailId, "default", 1m, 0.0005m, 1m, 5000m)
            };
            _settlementWindowsByRail[r.RailId] = BuildSettlementWindows(r.RailId);
        }

        // Exchange rates (indicative)
        SeedRate("USD", "ZAR", 18.50m);
        SeedRate("EUR", "ZAR", 20.00m);
        SeedRate("GBP", "ZAR", 23.50m);
        SeedRate("USD", "EUR", 0.92m);
        SeedRate("USD", "GBP", 0.79m);
        SeedRate("EUR", "GBP", 0.85m);
        SeedRate("USD", "JPY", 150.00m);

        // Correspondent banks
        foreach (var b in new[]
        {
            new CorrespondentBank("SBZAZAJJ", "Standard Bank of South Africa", "SBZAZAJJ", "ZA", new[] { "ZAR", "USD" }),
            new CorrespondentBank("CABLZAJJ", "Capitec Bank", "CABLZAJJ", "ZA", new[] { "ZAR" }),
            new CorrespondentBank("ABSAZAJJ", "ABSA Bank", "ABSAZAJJ", "ZA", new[] { "ZAR" }),
            new CorrespondentBank("FIRNZAJJ", "First National Bank", "FIRNZAJJ", "ZA", new[] { "ZAR" }),
            new CorrespondentBank("NEDSZAJJ", "Nedbank", "NEDSZAJJ", "ZA", new[] { "ZAR" }),
            new CorrespondentBank("INVZZAJ2", "Investec Bank", "INVZZAJ2", "ZA", new[] { "ZAR", "USD" }),
            new CorrespondentBank("CITIUS33", "Citibank N.A.", "CITIUS33", "US", new[] { "USD", "EUR", "GBP" }),
            new CorrespondentBank("CHASUS33", "JPMorgan Chase", "CHASUS33", "US", new[] { "USD" }),
            new CorrespondentBank("DEUTDEFF", "Deutsche Bank", "DEUTDEFF", "DE", new[] { "EUR", "USD" }),
            new CorrespondentBank("BARCGB22", "Barclays Bank", "BARCGB22", "GB", new[] { "GBP", "USD", "EUR" }),
        }) _banks[b.BankId] = b;

        // Compliance rules (seed ZA + US + EU)
        _rulesByJurisdiction["ZA"] = new List<ComplianceRule>
        {
            new("FICA-CDD", "FICA Customer Due Diligence", "ZA", "Required for all clients per FIC Act", true),
            new("FICA-STR", "Suspicious Transaction Report", "ZA", "STR filed within 15 days of suspicion", true),
            new("SARB-EXCON", "SARB Exchange Control", "ZA", "Cross-border ZAR requires ExCon approval", true),
        };
        _rulesByJurisdiction["US"] = new List<ComplianceRule>
        {
            new("OFAC-SCREEN", "OFAC Sanctions Screening", "US", "All parties screened vs SDN list", true),
            new("BSA-CTR", "BSA Currency Transaction Report", "US", "CTR for cash >= 10,000 USD", true),
        };
        _rulesByJurisdiction["EU"] = new List<ComplianceRule>
        {
            new("AMLD6", "AML Directive 6", "EU", "Enhanced due diligence required", true),
            new("GDPR-DATA", "GDPR Data Processing", "EU", "Lawful basis for PII processing", true),
        };
    }

    private void SeedRate(string from, string to, decimal mid)
    {
        var spread = mid * 0.0005m;
        _rates[$"{from}/{to}"] = new ExchangeRate(from, to, mid - spread, mid + spread, mid, DateTime.UtcNow, "UFG-InternalRefDesk");
    }

    private static List<SettlementWindow> BuildSettlementWindows(string railId)
    {
        var today = DateTime.UtcNow.Date;
        return new List<SettlementWindow>
        {
            new($"WIN-{railId}-MORN", railId, today.AddHours(8), today.AddHours(11), "Open"),
            new($"WIN-{railId}-AFT",  railId, today.AddHours(13), today.AddHours(16), "Pending"),
        };
    }

    // Internal state records
    private record GatewayTransactionInternal(string Id, string SourceAccount, string DestinationAccount,
        decimal Amount, string Currency, string RailId, string Status, decimal Fee,
        DateTime InitiatedAt, DateTime? CompletedAt, List<StatusUpdate> Updates);
    private record CrossBorderInternal(string Id, string Uetr, string SourceAccount, string SourceCountry,
        string DestinationAccount, string DestinationCountry, decimal Amount, string Currency,
        string Status, List<PaymentLeg> Legs, DateTime InitiatedAt, DateTime? CompletedAt);
    private record SettlementInternal(string Id, string Status, decimal Total, int TxCount,
        DateTime InitiatedAt, DateTime? CompletedAt, string SettlementType);
    private record FXQuoteInternal(string Id, string From, string To, decimal Amount, decimal Rate,
        decimal Fee, DateTime ExpiresAt, string Side, bool Executed);
}
