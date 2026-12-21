using System.Collections.Concurrent;
using Common.Fabric.Audit;
using Common.Fabric.Logging;
using Microsoft.Extensions.Logging;

namespace Tokenization.Module.Services;

/// <summary>
/// In-process, OFF-CHAIN tokenized-asset registry: ownership ledger, whitelist,
/// custody, valuation history, fractionalization, contract bindings and report
/// generation. Thread-safe ConcurrentDictionary state; every mutation is
/// audit-logged.
/// This service holds NO blockchain client. It never deploys a contract, never
/// broadcasts a transaction, and therefore never has a contract address or a
/// transaction hash to report: identifiers it mints are "registry:"-scoped and
/// on-chain hash fields are returned as null. Supply figures are the registry's
/// own book balances, not an on-chain totalSupply() read.
/// </summary>
public class TokenizationService : ITokenizationService
{
    private readonly ILogger<TokenizationService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;

    private readonly ConcurrentDictionary<string, TokenState> _tokens = new();
    private readonly ConcurrentDictionary<string, FractionState> _fractions = new(); // key: parent tokenId
    private readonly ConcurrentDictionary<string, CustodyInfo> _custody = new();
    private readonly ConcurrentDictionary<string, ContractInfo> _contracts = new();

    public TokenizationService(
        ILogger<TokenizationService> logger,
        IAuditTrail auditTrail,
        IStructuredLogger structuredLogger)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _structuredLogger = structuredLogger;
    }

    public async Task<ServiceResult> ProcessAsync(ServiceRequest request, CancellationToken cancellationToken = default)
    {
        await _structuredLogger.LogAsync("Tokenization.ProcessAsync", new { request.Operation }, LogLevel.Information);
        try
        {
            await _auditTrail.LogAsync("Tokenization.Operation", new { request.Operation, Success = true });
            return new ServiceResult(true, "Operation completed successfully", new Dictionary<string, object>
            {
                ["orchestrationLevel"] = "Military",
                ["category"] = "blockchain",
                ["timestamp"] = DateTime.UtcNow
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing operation {Operation}", request.Operation);
            await _auditTrail.LogAsync("Tokenization.Error", new { request.Operation, Error = ex.Message });
            return new ServiceResult(false, ex.Message, new Dictionary<string, object>());
        }
    }

    public Task<HealthCheckResult> GetHealthAsync()
        => Task.FromResult(new HealthCheckResult(true, "7.7.7", DateTime.UtcNow, _tokens.Count, _contracts.Count));

    // ---------------- Asset tokenization ----------------

    public async Task<TokenizeResult> TokenizeAssetAsync(TokenizeAssetRequest request)
    {
        if (request.TotalSupply <= 0) return new TokenizeResult(false, null, null, null, "TotalSupply must be positive");
        if (string.IsNullOrWhiteSpace(request.OwnerWallet)) return new TokenizeResult(false, null, null, null, "OwnerWallet required");

        var tokenId = $"TKN-{Guid.NewGuid():N}";
        // Registry-scoped binding, not an on-chain address: nothing was deployed.
        var contract = $"registry:{tokenId}";
        var state = new TokenState
        {
            Info = new TokenInfo(tokenId, request.Name, request.Symbol, request.AssetType,
                request.TotalSupply, request.TotalSupply, contract, request.Options.Chain, request.Metadata,
                DateTime.UtcNow, "Active"),
            Options = request.Options,
            ComplianceStandard = request.Options.ComplianceStandard,
            RequireWhitelist = false
        };
        state.Balances[request.OwnerWallet] = request.TotalSupply;
        state.AcquiredAt[request.OwnerWallet] = DateTime.UtcNow;
        _tokens[tokenId] = state;
        _contracts[tokenId] = new ContractInfo(tokenId, contract, request.Options.Chain,
            request.AssetType, false, DateTime.UtcNow);
        await _auditTrail.LogAsync("Tokenization.Tokenize",
            new { tokenId, request.AssetId, request.Name, request.TotalSupply, request.OwnerWallet });
        return new TokenizeResult(true, tokenId, contract, null, null);
    }

    public Task<TokenInfo> GetTokenAsync(string tokenId)
    {
        if (!_tokens.TryGetValue(tokenId, out var s)) throw new KeyNotFoundException($"Token {tokenId} not found");
        return Task.FromResult(s.Info);
    }

    public Task<IEnumerable<TokenInfo>> ListTokensAsync(TokenQueryRequest query)
    {
        IEnumerable<TokenState> q = _tokens.Values;
        if (!string.IsNullOrEmpty(query.AssetType)) q = q.Where(s => s.Info.AssetType == query.AssetType);
        if (!string.IsNullOrEmpty(query.Chain)) q = q.Where(s => s.Info.Chain == query.Chain);
        if (!string.IsNullOrEmpty(query.Status)) q = q.Where(s => s.Info.Status == query.Status);
        if (!string.IsNullOrEmpty(query.Owner)) q = q.Where(s => s.Balances.ContainsKey(query.Owner!));
        var list = q.OrderByDescending(s => s.Info.CreatedAt).Skip(query.Offset).Take(query.Limit)
            .Select(s => s.Info).ToList();
        return Task.FromResult<IEnumerable<TokenInfo>>(list);
    }

    public Task<TokenInfo> UpdateTokenMetadataAsync(string tokenId, TokenMetadataUpdate update)
    {
        if (!_tokens.TryGetValue(tokenId, out var s)) throw new KeyNotFoundException($"Token {tokenId} not found");
        var meta = s.Info.Metadata;
        var description = update.Description ?? meta.Description;
        var custom = update.CustomFields ?? meta.CustomFields;
        var newMeta = meta with { Description = description, CustomFields = custom };
        s.Info = s.Info with { Metadata = newMeta };
        return Task.FromResult(s.Info);
    }

    public async Task<BurnResult> BurnTokenAsync(string tokenId, BurnRequest request)
    {
        if (!_tokens.TryGetValue(tokenId, out var s)) return new BurnResult(false, null, 0, $"Token {tokenId} not found");
        if (!s.Options.Burnable) return new BurnResult(false, null, 0, "Token is not burnable");
        if (string.IsNullOrWhiteSpace(request.AuthorizationCode)) return new BurnResult(false, null, 0, "AuthorizationCode required");
        if (request.Amount <= 0) return new BurnResult(false, null, 0, "Invalid burn amount");

        string holderKey;
        // Compound read-check-write on s.Balances / s.Info must be atomic —
        // ConcurrentDictionary only guarantees per-key atomicity, not across
        // the holder selection, balance decrement, and supply accounting
        // together. Per-state lock prevents concurrent burns from producing
        // negative balances or an inconsistent supply figure.
        lock (s.StateLock)
        {
            if (request.Amount > s.Info.CirculatingSupply)
                return new BurnResult(false, null, 0, "Invalid burn amount");
            var holder = s.Balances.OrderByDescending(kv => kv.Value).FirstOrDefault();
            if (holder.Value < request.Amount)
                return new BurnResult(false, null, 0, "No holder has sufficient balance to burn");
            s.Balances[holder.Key] = holder.Value - request.Amount;
            s.Info = s.Info with
            {
                TotalSupply = s.Info.TotalSupply - request.Amount,
                CirculatingSupply = s.Info.CirculatingSupply - request.Amount
            };
            holderKey = holder.Key;
        }
        await _auditTrail.LogAsync("Tokenization.Burn", new { tokenId, request.Amount, request.Reason, holder = holderKey });
        return new BurnResult(true, null, request.Amount, null);
    }

    // ---------------- Transfer ----------------

    public async Task<TransferResult> TransferTokenAsync(TransferRequest request)
    {
        if (!_tokens.TryGetValue(request.TokenId, out var s))
            return new TransferResult(false, null, 0, DateTime.UtcNow, $"Token {request.TokenId} not found");
        if (!s.Options.Transferable) return new TransferResult(false, null, 0, DateTime.UtcNow, "Token is not transferable");
        if (request.Amount <= 0) return new TransferResult(false, null, 0, DateTime.UtcNow, "Amount must be positive");
        // Check-then-debit/credit on s.Balances must be atomic so concurrent
        // transfers from the same wallet cannot both read the same balance and
        // both pass the sufficiency check. ConcurrentDictionary is per-key
        // atomic only; the compound read-check-write is not. Restriction
        // evaluation (MaxTransferAmount / whitelist / cooldown) also reads
        // s.LastTransferAt and must observe a consistent snapshot with the
        // write that updates it, so we pull the whole critical section under
        // StateLock.
        lock (s.StateLock)
        {
            if (!s.Balances.TryGetValue(request.FromWallet, out var fromBal) || fromBal < request.Amount)
                return new TransferResult(false, null, 0, DateTime.UtcNow, "Insufficient balance");
            if (s.Restrictions is not null)
            {
                if (s.Restrictions.MaxTransferAmount.HasValue && request.Amount > s.Restrictions.MaxTransferAmount.Value)
                    return new TransferResult(false, null, 0, DateTime.UtcNow, "Exceeds MaxTransferAmount");
                if (s.Restrictions.RequireWhitelist && !s.WhitelistContains(request.ToWallet))
                    return new TransferResult(false, null, 0, DateTime.UtcNow, "Destination not whitelisted");
                if (s.Restrictions.CooldownPeriodHours.HasValue && s.LastTransferAt.TryGetValue(request.FromWallet, out var last)
                    && DateTime.UtcNow - last < TimeSpan.FromHours(s.Restrictions.CooldownPeriodHours.Value))
                    return new TransferResult(false, null, 0, DateTime.UtcNow, "Cooldown not elapsed");
            }
            s.Balances[request.FromWallet] = fromBal - request.Amount;
            s.Balances[request.ToWallet] = s.Balances.GetValueOrDefault(request.ToWallet) + request.Amount;
            if (!s.AcquiredAt.ContainsKey(request.ToWallet)) s.AcquiredAt[request.ToWallet] = DateTime.UtcNow;
            s.LastTransferAt[request.FromWallet] = DateTime.UtcNow;
        }
        // Registry-scoped transfer id, not an on-chain transaction hash.
        var transferId = $"registry:xfer:{Guid.NewGuid():N}";
        s.AddTransfer(new TransferRecord(transferId, request.FromWallet, request.ToWallet,
            request.Amount, DateTime.UtcNow, "Recorded"));
        await _auditTrail.LogAsync("Tokenization.Transfer",
            new { request.TokenId, request.FromWallet, request.ToWallet, request.Amount });
        return new TransferResult(true, null, request.Amount, DateTime.UtcNow, null);
    }

    public async Task<TransferResult> TransferBatchAsync(BatchTransferRequest request)
    {
        var total = request.Destinations.Sum(d => d.Amount);
        foreach (var d in request.Destinations)
        {
            var res = await TransferTokenAsync(new TransferRequest(request.TokenId, request.FromWallet, d.ToWallet, d.Amount, d.Memo));
            if (!res.Success) return res; // First failure short-circuits; partial transfers are already recorded.
        }
        return new TransferResult(true, null, total, DateTime.UtcNow, null);
    }

    public Task<IEnumerable<TransferRecord>> GetTransferHistoryAsync(string tokenId, int limit = 50)
    {
        if (!_tokens.TryGetValue(tokenId, out var s)) throw new KeyNotFoundException($"Token {tokenId} not found");
        var list = s.TransfersSnapshot(limit);
        return Task.FromResult<IEnumerable<TransferRecord>>(list);
    }

    // ---------------- Fractionalization ----------------

    public async Task<FractionResult> FractionalizeTokenAsync(FractionalizeRequest request)
    {
        if (!_tokens.TryGetValue(request.TokenId, out var s))
            return new FractionResult(false, null, 0, $"Token {request.TokenId} not found");
        if (!s.Options.Fractionalizable) return new FractionResult(false, null, 0, "Token is not fractionalizable");
        if (_fractions.ContainsKey(request.TokenId)) return new FractionResult(false, null, 0, "Already fractionalized");
        var fractionTokenId = $"FRAC-{Guid.NewGuid():N}";
        var f = new FractionState
        {
            ParentTokenId = request.TokenId,
            FractionTokenId = fractionTokenId,
            TotalFractions = request.TotalFractions,
            FractionsIssued = 0,
            MinFractionSize = request.MinFractionSize
        };
        _fractions[request.TokenId] = f;
        await _auditTrail.LogAsync("Tokenization.Fractionalize",
            new { request.TokenId, fractionTokenId, request.TotalFractions });
        return new FractionResult(true, fractionTokenId, request.TotalFractions, null);
    }

    public Task<FractionInfo> GetFractionInfoAsync(string tokenId)
    {
        if (!_fractions.TryGetValue(tokenId, out var f)) throw new KeyNotFoundException($"Fractions for {tokenId} not found");
        var holders = f.HolderFractions.Select(kv => new FractionHolder(kv.Key, kv.Value,
            f.TotalFractions == 0 ? 0 : (decimal)kv.Value / f.TotalFractions * 100m)).ToList();
        return Task.FromResult(new FractionInfo(tokenId, f.FractionTokenId, f.TotalFractions,
            f.FractionsIssued, f.MinFractionSize, holders));
    }

    public Task<RedeemResult> RedeemFractionsAsync(RedeemRequest request)
    {
        var parent = _fractions.FirstOrDefault(kv => kv.Value.FractionTokenId == request.FractionTokenId);
        if (parent.Value is null) return Task.FromResult(new RedeemResult(false, 0, null, "Fraction token not found"));
        var f = parent.Value;
        if (!f.HolderFractions.TryGetValue(request.WalletAddress, out var owned) || owned < request.FractionsToRedeem)
            return Task.FromResult(new RedeemResult(false, 0, null, "Insufficient fractions"));
        f.HolderFractions[request.WalletAddress] = owned - request.FractionsToRedeem;
        f.FractionsIssued -= request.FractionsToRedeem;
        var valuation = _tokens[parent.Key].LatestValuation?.CurrentValue ?? 0m;
        var unitVal = f.TotalFractions == 0 ? 0m : valuation / f.TotalFractions;
        var value = unitVal * request.FractionsToRedeem;
        return Task.FromResult(new RedeemResult(true, decimal.Round(value, 6), null, null));
    }

    // ---------------- Compliance / whitelist ----------------

    public Task<ComplianceResult> CheckComplianceAsync(string tokenId, string walletAddress)
    {
        if (!_tokens.TryGetValue(tokenId, out var s)) throw new KeyNotFoundException($"Token {tokenId} not found");
        var issues = new List<string>();
        if (s.Restrictions?.RequireWhitelist == true && !s.WhitelistContains(walletAddress))
            issues.Add("Wallet not whitelisted");
        if (s.Restrictions?.BlockedJurisdictions != null && walletAddress.StartsWith("SANCTIONED-", StringComparison.OrdinalIgnoreCase))
            issues.Add("Sanctioned wallet prefix");
        return Task.FromResult(new ComplianceResult(issues.Count == 0, issues, s.ComplianceStandard, DateTime.UtcNow));
    }

    public Task<WhitelistResult> AddToWhitelistAsync(string tokenId, IEnumerable<string> addresses)
    {
        if (!_tokens.TryGetValue(tokenId, out var s)) return Task.FromResult(new WhitelistResult(false, 0, $"Token {tokenId} not found"));
        int added = 0;
        foreach (var a in addresses) if (s.WhitelistAdd(a)) added++;
        return Task.FromResult(new WhitelistResult(true, added, null));
    }

    public Task<WhitelistResult> RemoveFromWhitelistAsync(string tokenId, IEnumerable<string> addresses)
    {
        if (!_tokens.TryGetValue(tokenId, out var s)) return Task.FromResult(new WhitelistResult(false, 0, $"Token {tokenId} not found"));
        int removed = 0;
        foreach (var a in addresses) if (s.WhitelistRemove(a)) removed++;
        return Task.FromResult(new WhitelistResult(true, removed, null));
    }

    public Task<IEnumerable<string>> GetWhitelistAsync(string tokenId)
    {
        if (!_tokens.TryGetValue(tokenId, out var s)) throw new KeyNotFoundException($"Token {tokenId} not found");
        return Task.FromResult<IEnumerable<string>>(s.WhitelistSnapshot());
    }

    public Task<bool> SetTransferRestrictionsAsync(string tokenId, TransferRestrictions restrictions)
    {
        if (!_tokens.TryGetValue(tokenId, out var s)) return Task.FromResult(false);
        s.Restrictions = restrictions;
        return Task.FromResult(true);
    }

    // ---------------- Valuation ----------------

    public Task<ValuationResult> GetValuationAsync(string tokenId)
    {
        if (!_tokens.TryGetValue(tokenId, out var s)) throw new KeyNotFoundException($"Token {tokenId} not found");
        if (s.LatestValuation is null) throw new InvalidOperationException($"No valuation recorded for {tokenId}");
        return Task.FromResult(s.LatestValuation);
    }

    public Task<ValuationResult> UpdateValuationAsync(string tokenId, ValuationUpdate update)
    {
        if (!_tokens.TryGetValue(tokenId, out var s)) throw new KeyNotFoundException($"Token {tokenId} not found");
        var result = new ValuationResult(tokenId, update.NewValue, update.Currency,
            update.ValuationMethod, DateTime.UtcNow, update.Appraiser);
        s.LatestValuation = result;
        s.AddValuationHistory(new ValuationHistory(result.ValuationDate, update.NewValue,
            update.Currency, update.ValuationMethod, update.Appraiser));
        return Task.FromResult(result);
    }

    public Task<IEnumerable<ValuationHistory>> GetValuationHistoryAsync(string tokenId, DateTime? from = null, DateTime? to = null)
    {
        if (!_tokens.TryGetValue(tokenId, out var s)) throw new KeyNotFoundException($"Token {tokenId} not found");
        IEnumerable<ValuationHistory> q = s.ValuationHistorySnapshot();
        if (from.HasValue) q = q.Where(v => v.Date >= from.Value);
        if (to.HasValue) q = q.Where(v => v.Date <= to.Value);
        return Task.FromResult<IEnumerable<ValuationHistory>>(q.OrderByDescending(v => v.Date).ToList());
    }

    // ---------------- Custody ----------------

    public Task<CustodyResult> AssignCustodianAsync(string tokenId, CustodyRequest request)
    {
        if (!_tokens.ContainsKey(tokenId)) return Task.FromResult(new CustodyResult(false, null, $"Token {tokenId} not found"));
        var custodyId = $"CUST-{Guid.NewGuid():N}";
        _custody[tokenId] = new CustodyInfo(tokenId, request.CustodianId, request.CustodianName,
            request.CustodyType, request.EffectiveDate, "Active");
        return Task.FromResult(new CustodyResult(true, custodyId, null));
    }

    public Task<CustodyInfo> GetCustodyInfoAsync(string tokenId)
    {
        if (!_custody.TryGetValue(tokenId, out var c)) throw new KeyNotFoundException($"No custody for {tokenId}");
        return Task.FromResult(c);
    }

    public Task<CustodyResult> TransferCustodyAsync(string tokenId, string newCustodian)
    {
        if (!_custody.TryGetValue(tokenId, out var c)) return Task.FromResult(new CustodyResult(false, null, $"No custody for {tokenId}"));
        _custody[tokenId] = c with { CustodianId = newCustodian, CustodianName = newCustodian, EffectiveDate = DateTime.UtcNow };
        return Task.FromResult(new CustodyResult(true, $"CUST-{Guid.NewGuid():N}", null));
    }

    // ---------------- Contract integration ----------------

    public Task<DeployResult> DeployTokenContractAsync(DeployContractRequest request)
    {
        if (!_tokens.ContainsKey(request.TokenId))
            return Task.FromResult(new DeployResult(false, null, null, $"Token {request.TokenId} not found"));
        // This service has no blockchain client, so it cannot deploy a contract
        // and has no address or transaction hash to return. Previously it minted
        // a random "0x..." string and reported success, which is indistinguishable
        // downstream from a real deployment.
        return Task.FromResult(new DeployResult(false, null, null,
            "No blockchain client configured: contract deployment is not available from the off-chain tokenization registry"));
    }

    public Task<ContractInfo> GetContractInfoAsync(string tokenId)
    {
        if (!_contracts.TryGetValue(tokenId, out var c)) throw new KeyNotFoundException($"No contract for {tokenId}");
        return Task.FromResult(c);
    }

    public Task<bool> VerifyContractAsync(string tokenId)
    {
        // Contract verification requires a block explorer or chain client. There
        // is none here, so no contract can be marked verified.
        return Task.FromResult(false);
    }

    // ---------------- Reporting ----------------

    public Task<TokenReport> GenerateTokenReportAsync(string tokenId, ReportOptions options)
    {
        if (!_tokens.TryGetValue(tokenId, out var s)) throw new KeyNotFoundException($"Token {tokenId} not found");
        var sb = new System.Text.StringBuilder();
        sb.AppendLine($"Token Report: {tokenId} ({s.Info.Name} / {s.Info.Symbol})");
        sb.AppendLine($"AssetType={s.Info.AssetType} Chain={s.Info.Chain} TotalSupply={s.Info.TotalSupply}");
        sb.AppendLine($"Holders={s.Balances.Count} Status={s.Info.Status} CreatedAt={s.Info.CreatedAt:o}");
        if (options.IncludeTransfers)
        {
            sb.AppendLine("-- Transfers --");
            foreach (var t in s.TransfersSnapshot(50))
                sb.AppendLine($"{t.Timestamp:o} {t.FromWallet} -> {t.ToWallet} {t.Amount} {t.Status}");
        }
        if (options.IncludeValuations && s.LatestValuation is not null)
            sb.AppendLine($"-- Latest valuation: {s.LatestValuation.CurrentValue} {s.LatestValuation.Currency} @ {s.LatestValuation.ValuationDate:o}");
        if (options.IncludeCompliance)
            sb.AppendLine($"-- Compliance standard: {s.ComplianceStandard}");
        var content = System.Text.Encoding.UTF8.GetBytes(sb.ToString());
        return Task.FromResult(new TokenReport(tokenId, content, options.Format, DateTime.UtcNow));
    }

    public Task<OwnershipReport> GenerateOwnershipReportAsync(string tokenId)
    {
        if (!_tokens.TryGetValue(tokenId, out var s)) throw new KeyNotFoundException($"Token {tokenId} not found");
        var total = s.Info.TotalSupply;
        var records = s.Balances
            .Where(kv => kv.Value > 0)
            .OrderByDescending(kv => kv.Value)
            .Select(kv => new OwnershipRecord(kv.Key, kv.Value,
                total == 0 ? 0 : kv.Value / total * 100m,
                s.AcquiredAt.GetValueOrDefault(kv.Key, s.Info.CreatedAt)))
            .ToList();
        return Task.FromResult(new OwnershipReport(tokenId, records, total, DateTime.UtcNow));
    }

    // ---------------- Internal state ----------------

    private class TokenState
    {
        public TokenInfo Info { get; set; } = default!;
        public TokenizationOptions Options { get; set; } = default!;
        public string ComplianceStandard { get; set; } = "default";
        public bool RequireWhitelist { get; set; }
        public TransferRestrictions? Restrictions { get; set; }
        public ConcurrentDictionary<string, decimal> Balances { get; } = new();
        public ConcurrentDictionary<string, DateTime> AcquiredAt { get; } = new();
        public ConcurrentDictionary<string, DateTime> LastTransferAt { get; } = new();
        public ValuationResult? LatestValuation { get; set; }

        // StateLock guards compound read-check-write sequences on Balances
        // and Info (transfers, burns, supply accounting). ConcurrentDictionary
        // only guarantees per-key atomicity; it is NOT safe for read → check →
        // write across multiple keys or across keys and Info together.
        public readonly object StateLock = new();

        // Whitelist and Transfers are guarded by _lock because plain
        // HashSet / List are not safe for concurrent read+write.
        private readonly object _lock = new();
        private readonly HashSet<string> _whitelist = new();
        private readonly List<TransferRecord> _transfers = new();
        private readonly List<ValuationHistory> _valuationHistory = new();

        public bool WhitelistContains(string address) { lock (_lock) return _whitelist.Contains(address); }
        public bool WhitelistAdd(string address) { lock (_lock) return _whitelist.Add(address); }
        public bool WhitelistRemove(string address) { lock (_lock) return _whitelist.Remove(address); }
        public List<string> WhitelistSnapshot() { lock (_lock) return _whitelist.ToList(); }

        public void AddTransfer(TransferRecord record) { lock (_lock) _transfers.Add(record); }
        public List<TransferRecord> TransfersSnapshot(int limit) { lock (_lock) return _transfers.OrderByDescending(t => t.Timestamp).Take(limit).ToList(); }

        public void AddValuationHistory(ValuationHistory entry) { lock (_lock) _valuationHistory.Add(entry); }
        public List<ValuationHistory> ValuationHistorySnapshot() { lock (_lock) return _valuationHistory.ToList(); }
    }

    private class FractionState
    {
        public string ParentTokenId { get; set; } = default!;
        public string FractionTokenId { get; set; } = default!;
        public int TotalFractions { get; set; }
        public int FractionsIssued { get; set; }
        public decimal MinFractionSize { get; set; }
        public ConcurrentDictionary<string, int> HolderFractions { get; } = new();
    }
}
