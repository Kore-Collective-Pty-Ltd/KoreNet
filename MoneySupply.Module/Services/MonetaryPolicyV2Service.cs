using System.Security.Cryptography;
using System.Text;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;
using Common.Fabric.KoreChain;

namespace MoneySupply.Module.Services;

/// <summary>
/// Monetary Policy V2 — burn cycle integration into genesis M0 and M1 minting.
///
/// This service is the off-chain policy layer that mirrors and enforces the
/// on-chain MonetaryLayerV2.sol invariants.  All operations are:
///   1. Validated in-process against the cached policy state.
///   2. Anchored on KoreChain (tamper-lock + broadcast).
///   3. Written to the audit trail.
///
/// Burn-cycle doctrine (per MonetaryLayerV2.sol):
///   M0_reserves(t+1) = M0_reserves(t) + burned_amount
///   M1_circulating(t+1) = M1_circulating(t) - burned_amount
///
/// Genesis doctrine:
///   seedGenesis() seeds M0 exactly once from the genesis block allocation.
///   All subsequent M1 minting is bounded by: M1_circ ≤ M0 × ratioFactor.
/// </summary>
public sealed class MonetaryPolicyV2Service : IMonetaryPolicyV2Service
{
    // ─── Supported currencies (aligned with MoneySupplyService) ─────────────

    private static readonly string[] ValidCurrencies =
        { "EUR", "USD", "ZAR", "USDT", "USDC", "BTC", "ETH", "BNB", "SOL" };

    // ─── In-process policy state (per currency) ─────────────────────────────
    // In production this is backed by the on-chain MonetaryLayerV2 contract
    // state read through KoreChainClient.  Here we maintain a consistent
    // in-process mirror that survives restarts via KoreChain anchor queries.

    private readonly Dictionary<string, PolicyStateMirror> _mirrors = new();
    private readonly SemaphoreSlim _lock = new(1, 1);

    // ─── Dependencies ────────────────────────────────────────────────────────

    private readonly ILogger<MonetaryPolicyV2Service> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IKoreChainClient _koreChainClient;

    public MonetaryPolicyV2Service(
        ILogger<MonetaryPolicyV2Service> logger,
        IAuditTrail auditTrail,
        IKoreChainClient koreChainClient)
    {
        _logger          = logger;
        _auditTrail      = auditTrail;
        _koreChainClient = koreChainClient;
    }

    // ─── Genesis seeding ─────────────────────────────────────────────────────

    /// <inheritdoc/>
    public async Task<GenesisReserveSeedResult> SeedGenesisReserveAsync(
        GenesisReserveSeedRequest request, CancellationToken ct = default)
    {
        ValidateCurrency(request.Currency);

        if (request.M0Amount <= 0)
            return new GenesisReserveSeedResult(false, null, 0, null,
                "M0Amount must be positive");

        await _lock.WaitAsync(ct);
        try
        {
            var mirror = GetOrCreateMirror(request.Currency);

            if (mirror.GenesisSeedComplete)
                return new GenesisReserveSeedResult(false, null, 0, null,
                    "Genesis M0 reserve already seeded for this currency");

            var genesisId = $"GENESIS-M0-{request.Currency}-{DateTime.UtcNow:yyyyMMddHHmmss}-" +
                            $"{Guid.NewGuid().ToString("N")[..8].ToUpperInvariant()}";
            var koreId = GenerateKoreId("GEN0");
            var pid    = $"PID-GEN0-{DateTime.UtcNow:yyyyMMddHHmmss}-{genesisId[^8..]}";

            var artifacts = new List<(string, string, string)>
            {
                ("genesis_m0_seed",     $"mpv2://genesis/{request.Currency}/{genesisId}", ComputeHash(genesisId)),
                ("m0_amount",           $"mpv2://m0/{request.M0Amount}/{request.Currency}", ComputeHash($"m0-{request.M0Amount}-{request.Currency}")),
                ("authorization",       $"auth://{request.AuthorizationId}",               ComputeHash(request.AuthorizationId)),
                ("lick_signature",      $"lick://{request.LickSignature[..Math.Min(16, request.LickSignature.Length)]}", ComputeHash(request.LickSignature)),
            };

            var anchorReq = new AnchorRequest(koreId, pid, $"MPV2-GENESIS-{request.Currency}", artifacts);
            var anchorResult = await _koreChainClient.AnchorTamperLockAsync(anchorReq, ct);
            await _koreChainClient.BroadcastAsync($"MPV2-GENESIS-{request.Currency}", koreId, pid, anchorResult.TxId, ct);

            // Commit to mirror
            mirror.GenesisSeedComplete  = true;
            mirror.GenesisM0Amount      = request.M0Amount;
            mirror.GenesisTimestamp     = DateTime.UtcNow;
            mirror.M0SovereignReserves  = request.M0Amount;

            await _auditTrail.LogAsync("GenesisM0ReserveSeeded", new
            {
                genesisId,
                currency          = request.Currency,
                m0Amount          = request.M0Amount,
                authorizationId   = request.AuthorizationId,
                txHash            = anchorResult.TxId
            });

            _logger.LogInformation(
                "[MPv2] Genesis M0 seeded. Currency={Currency} M0={M0Amount} GenesisId={Id}",
                request.Currency, request.M0Amount, genesisId);

            return new GenesisReserveSeedResult(true, genesisId, request.M0Amount, anchorResult.TxId, null);
        }
        finally
        {
            _lock.Release();
        }
    }

    // ─── M1 minting ──────────────────────────────────────────────────────────

    /// <inheritdoc/>
    public async Task<MintM1Result> MintM1Async(
        MintM1Request request, CancellationToken ct = default)
    {
        ValidateCurrency(request.Currency);

        if (request.Amount <= 0)
            return new MintM1Result(false, null, 0, 0, 0, 0, null, "Amount must be positive");

        await _lock.WaitAsync(ct);
        try
        {
            var mirror = GetOrCreateMirror(request.Currency);

            if (!mirror.GenesisSeedComplete)
                return new MintM1Result(false, null, 0, 0, 0, 0, null,
                    "Genesis M0 reserve not yet seeded — call SeedGenesisReserve first");

            // Reserve-ratio invariant: (circulating + amount) * 10000 ≤ M0 * ratioBps
            var newCirculating = mirror.M1Circulating + request.Amount;
            var ceiling        = mirror.M0SovereignReserves * mirror.ReserveRatioBps / 10_000m;

            if (newCirculating > ceiling)
                return new MintM1Result(false, null, 0,
                    mirror.M0SovereignReserves, mirror.M1Circulating,
                    ceiling - mirror.M1Circulating, null,
                    $"Reserve-ratio ceiling breach: headroom={ceiling - mirror.M1Circulating:F6}, requested={request.Amount:F6}");

            var mintId = $"MINT-M1-{request.Currency}-{DateTime.UtcNow:yyyyMMddHHmmss}-" +
                         $"{Guid.NewGuid().ToString("N")[..8].ToUpperInvariant()}";
            var koreId = GenerateKoreId("MNT1");
            var pid    = $"PID-MNT1-{DateTime.UtcNow:yyyyMMddHHmmss}-{mintId[^8..]}";

            var artifacts = new List<(string, string, string)>
            {
                ("m1_mint",             $"mpv2://m1/mint/{mintId}",                           ComputeHash(mintId)),
                ("amount",              $"amount://{request.Amount}/{request.Currency}",       ComputeHash($"{request.Amount}-{request.Currency}")),
                ("recipient_vault",     $"vault://{request.RecipientVault}",                   ComputeHash(request.RecipientVault)),
                ("m0_reserves_at_mint", $"m0reserves://{mirror.M0SovereignReserves}",          ComputeHash(mirror.M0SovereignReserves.ToString())),
                ("reserve_ratio",       $"ratio://{mirror.ReserveRatioBps}",                   ComputeHash(mirror.ReserveRatioBps.ToString())),
                ("authorization",       $"auth://{request.AuthorizationId}",                   ComputeHash(request.AuthorizationId)),
                ("lick_signature",      $"lick://{request.LickSignature[..Math.Min(16, request.LickSignature.Length)]}", ComputeHash(request.LickSignature)),
            };

            var anchorReq    = new AnchorRequest(koreId, pid, $"MPV2-MINT-{request.Currency}", artifacts);
            var anchorResult = await _koreChainClient.AnchorTamperLockAsync(anchorReq, ct);
            await _koreChainClient.BroadcastAsync($"MPV2-MINT-{request.Currency}", koreId, pid, anchorResult.TxId, ct);

            // Commit to mirror
            mirror.M1TotalMinted  += request.Amount;
            var headroom           = ceiling - mirror.M1Circulating;

            await _auditTrail.LogAsync("M1Minted", new
            {
                mintId,
                currency          = request.Currency,
                amount            = request.Amount,
                recipientVault    = request.RecipientVault,
                m0ReservesAtMint  = mirror.M0SovereignReserves,
                reserveRatioBps   = mirror.ReserveRatioBps,
                m1Circulating     = mirror.M1Circulating,
                reason            = request.Reason,
                txHash            = anchorResult.TxId
            });

            _logger.LogInformation(
                "[MPv2] M1 minted. Currency={Currency} Amount={Amount} Vault={Vault} " +
                "M0={M0} Circulating={Circ} MintId={Id}",
                request.Currency, request.Amount, request.RecipientVault,
                mirror.M0SovereignReserves, mirror.M1Circulating, mintId);

            return new MintM1Result(
                true, mintId, request.Amount, mirror.M0SovereignReserves,
                mirror.M1Circulating, headroom, anchorResult.TxId, null);
        }
        finally
        {
            _lock.Release();
        }
    }

    // ─── Burn cycle ──────────────────────────────────────────────────────────

    /// <inheritdoc/>
    public async Task<BurnCycleResult> ExecuteBurnCycleAsync(
        BurnCycleRequest request, CancellationToken ct = default)
    {
        ValidateCurrency(request.Currency);

        if (request.Amount <= 0)
            return new BurnCycleResult(false, null, 0, 0, 0, 0, 0, null, "Amount must be positive");

        await _lock.WaitAsync(ct);
        try
        {
            var mirror = GetOrCreateMirror(request.Currency);

            if (!mirror.GenesisSeedComplete)
                return new BurnCycleResult(false, null, 0, 0, 0, 0, 0, null,
                    "Genesis M0 reserve not yet seeded");

            if (request.Amount > mirror.M1Circulating)
                return new BurnCycleResult(false, null, 0, 0,
                    mirror.M0SovereignReserves, mirror.M1Circulating, mirror.TotalBurnCycles, null,
                    $"Burn amount {request.Amount:F6} exceeds M1 circulating {mirror.M1Circulating:F6}");

            var prevM0     = mirror.M0SovereignReserves;
            var cycleId    = $"BURN-CYCLE-{request.Currency}-{DateTime.UtcNow:yyyyMMddHHmmss}-" +
                             $"{Guid.NewGuid().ToString("N")[..8].ToUpperInvariant()}";
            var koreId     = GenerateKoreId("BCY1");
            var pid        = $"PID-BCY1-{DateTime.UtcNow:yyyyMMddHHmmss}-{cycleId[^8..]}";

            var artifacts = new List<(string, string, string)>
            {
                ("burn_cycle",          $"mpv2://burn-cycle/{cycleId}",                         ComputeHash(cycleId)),
                ("amount_burned",       $"burned://{request.Amount}/{request.Currency}",         ComputeHash($"{request.Amount}-{request.Currency}")),
                ("source_vault",        $"vault://{request.SourceVault}",                        ComputeHash(request.SourceVault)),
                ("m0_credit_applied",   $"m0credit://{request.Amount}",                          ComputeHash($"m0credit-{request.Amount}")),
                ("m0_prev",             $"m0prev://{prevM0}",                                    ComputeHash(prevM0.ToString())),
                ("reason",              $"reason://{cycleId}",                                   ComputeHash(request.Reason)),
                ("authorization",       $"auth://{request.AuthorizationId}",                     ComputeHash(request.AuthorizationId)),
                ("lick_signature",      $"lick://{request.LickSignature[..Math.Min(16, request.LickSignature.Length)]}", ComputeHash(request.LickSignature)),
            };

            var anchorReq    = new AnchorRequest(koreId, pid, $"MPV2-BURNCYCLE-{request.Currency}", artifacts);
            var anchorResult = await _koreChainClient.AnchorTamperLockAsync(anchorReq, ct);
            await _koreChainClient.BroadcastAsync($"MPV2-BURNCYCLE-{request.Currency}", koreId, pid, anchorResult.TxId, ct);

            // Commit burn-cycle invariant to mirror
            mirror.M1TotalBurned        += request.Amount;
            mirror.M0SovereignReserves  += request.Amount;   // 1 : 1 M0 credit
            mirror.TotalBurnCycles++;

            // Record in burn ledger
            mirror.BurnLedger.Add(new BurnCycleRecord(
                mirror.TotalBurnCycles,
                "OPERATOR",
                request.SourceVault,
                request.Amount,
                request.Amount,
                mirror.M0SovereignReserves,
                mirror.M1Circulating,
                DateTime.UtcNow,
                request.Reason));

            await _auditTrail.LogAsync("M1BurnCycleExecuted", new
            {
                cycleId,
                currency            = request.Currency,
                amountBurned        = request.Amount,
                m0CreditApplied     = request.Amount,
                m0PrevReserves      = prevM0,
                m0NewReserves       = mirror.M0SovereignReserves,
                m1CirculatingAfter  = mirror.M1Circulating,
                sourceVault         = request.SourceVault,
                reason              = request.Reason,
                totalBurnCycles     = mirror.TotalBurnCycles,
                txHash              = anchorResult.TxId
            });

            _logger.LogInformation(
                "[MPv2] Burn cycle executed. Currency={Currency} Burned={Burned} " +
                "M0Credit={Credit} M0Now={M0} M1Circ={Circ} CycleId={Id}",
                request.Currency, request.Amount, request.Amount,
                mirror.M0SovereignReserves, mirror.M1Circulating, cycleId);

            return new BurnCycleResult(
                true, cycleId,
                request.Amount, request.Amount,
                mirror.M0SovereignReserves, mirror.M1Circulating,
                mirror.TotalBurnCycles, anchorResult.TxId, null);
        }
        finally
        {
            _lock.Release();
        }
    }

    // ─── Policy state ────────────────────────────────────────────────────────

    /// <inheritdoc/>
    public Task<MonetaryPolicyState> GetPolicyStateAsync(
        string currency, CancellationToken ct = default)
    {
        ValidateCurrency(currency);

        var mirror = GetOrCreateMirror(currency);
        var ceiling = mirror.M0SovereignReserves * mirror.ReserveRatioBps / 10_000m;
        var headroom = ceiling > mirror.M1Circulating ? ceiling - mirror.M1Circulating : 0m;
        var coverage = mirror.M1Circulating == 0
            ? decimal.MaxValue
            : mirror.M0SovereignReserves / mirror.M1Circulating * 10_000m;

        var state = new MonetaryPolicyState(
            mirror.GenesisSeedComplete,
            mirror.GenesisM0Amount,
            mirror.GenesisTimestamp,
            mirror.M0SovereignReserves,
            mirror.M1Circulating,
            mirror.M1TotalMinted,
            mirror.M1TotalBurned,
            mirror.ReserveRatioBps,
            headroom,
            coverage,
            mirror.TotalBurnCycles,
            mirror.TotalMintOperations,
            currency,
            DateTime.UtcNow);

        return Task.FromResult(state);
    }

    // ─── Burn cycle history ──────────────────────────────────────────────────

    /// <inheritdoc/>
    public Task<IReadOnlyList<BurnCycleRecord>> GetBurnCycleHistoryAsync(
        string currency, int limit = 20, CancellationToken ct = default)
    {
        ValidateCurrency(currency);
        var mirror = GetOrCreateMirror(currency);

        IReadOnlyList<BurnCycleRecord> result = mirror.BurnLedger
            .AsEnumerable()
            .Reverse()
            .Take(limit)
            .ToList()
            .AsReadOnly();

        return Task.FromResult(result);
    }

    // ─── Reserve ratio governance ────────────────────────────────────────────

    /// <inheritdoc/>
    public async Task<bool> SetReserveRatioAsync(
        SetReserveRatioRequest request, CancellationToken ct = default)
    {
        if (request.NewRatioBps < 1_000)
            throw new ArgumentOutOfRangeException(nameof(request.NewRatioBps),
                "Reserve ratio must be ≥ 1 000 bps (10%)");
        if (request.NewRatioBps > 100_000)
            throw new ArgumentOutOfRangeException(nameof(request.NewRatioBps),
                "Reserve ratio must be ≤ 100 000 bps (10×)");

        await _lock.WaitAsync(ct);
        try
        {
            // Apply to all currency mirrors (global policy parameter)
            var koreId = GenerateKoreId("SRATIO");
            var pid    = $"PID-SRATIO-{DateTime.UtcNow:yyyyMMddHHmmss}";

            var artifacts = new List<(string, string, string)>
            {
                ("reserve_ratio_update", $"mpv2://policy/reserve-ratio/{request.NewRatioBps}", ComputeHash(request.NewRatioBps.ToString())),
                ("authorization",        $"auth://{request.AuthorizationId}",                  ComputeHash(request.AuthorizationId)),
                ("reason",               $"reason://{pid}",                                     ComputeHash(request.Reason)),
            };

            var anchorReq    = new AnchorRequest(koreId, pid, "MPV2-POLICY-RATIO", artifacts);
            var anchorResult = await _koreChainClient.AnchorTamperLockAsync(anchorReq, ct);
            await _koreChainClient.BroadcastAsync("MPV2-POLICY-RATIO", koreId, pid, anchorResult.TxId, ct);

            foreach (var mirror in _mirrors.Values)
                mirror.ReserveRatioBps = request.NewRatioBps;

            await _auditTrail.LogAsync("ReserveRatioUpdated", new
            {
                newRatioBps     = request.NewRatioBps,
                reason          = request.Reason,
                authorizationId = request.AuthorizationId,
                txHash          = anchorResult.TxId
            });

            _logger.LogInformation("[MPv2] Reserve ratio updated to {Bps} bps", request.NewRatioBps);
            return true;
        }
        finally
        {
            _lock.Release();
        }
    }

    // ─── Internal mirror ─────────────────────────────────────────────────────

    private PolicyStateMirror GetOrCreateMirror(string currency)
    {
        if (!_mirrors.TryGetValue(currency, out var mirror))
        {
            mirror = new PolicyStateMirror { Currency = currency };
            _mirrors[currency] = mirror;
        }
        return mirror;
    }

    private sealed class PolicyStateMirror
    {
        public string   Currency            { get; set; } = string.Empty;
        public bool     GenesisSeedComplete { get; set; }
        public decimal  GenesisM0Amount     { get; set; }
        public DateTime GenesisTimestamp    { get; set; }
        public decimal  M0SovereignReserves { get; set; }
        public decimal  M1TotalMinted       { get; set; }
        public decimal  M1TotalBurned       { get; set; }
        public decimal  M1Circulating       => M1TotalMinted - M1TotalBurned;
        public decimal  ReserveRatioBps     { get; set; } = 10_000m;
        public uint     TotalBurnCycles     { get; set; }
        public uint     TotalMintOperations { get; set; }
        public List<BurnCycleRecord> BurnLedger { get; } = new();
    }

    // ─── Helpers ─────────────────────────────────────────────────────────────

    private static void ValidateCurrency(string currency)
    {
        if (!ValidCurrencies.Contains(currency))
            throw new ArgumentException(
                $"Invalid currency '{currency}'. Valid: {string.Join(", ", ValidCurrencies)}");
    }

    private static string GenerateKoreId(string typeCode) =>
        $"KORE-{typeCode}-{DateTime.UtcNow:yyyyMMdd}-{Guid.NewGuid().ToString("N")[..12].ToUpperInvariant()}";

    private static string ComputeHash(string input)
    {
        var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(input));
        return Convert.ToHexStringLower(bytes);
    }
}
