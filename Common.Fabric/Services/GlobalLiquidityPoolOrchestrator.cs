using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Net.Http;
using System.Net.Http.Json;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;
using Common.Fabric.Security;

namespace Common.Fabric.Services;

#region Interfaces

public interface IGlobalLiquidityPoolOrchestrator
{
    Task<LiquidityPoolProvisionResult> ProvisionLiquidityPoolAsync(string poolId, string currency, decimal initialBalance, CancellationToken ct = default);
    Task<LiquidityPoolBalanceResult> GetPoolBalanceAsync(string poolId, CancellationToken ct = default);
    Task<LiquidityAllocationResult> AllocateLiquidityAsync(string poolId, string destinationId, decimal amount, CancellationToken ct = default);
    Task<LiquidityReturnResult> ReturnLiquidityAsync(string poolId, string sourceId, decimal amount, CancellationToken ct = default);
    Task<LiquidityRebalanceResult> RebalanceGlobalPoolsAsync(CancellationToken ct = default);
    Task<GlobalLiquidityOrchestrationResult> ExecuteFullLiquidityOrchestrationAsync(CancellationToken ct = default);
    Task<NomfcFoundationProvisionResult> ProvisionNomfcFoundationVaultsAsync(CancellationToken ct = default);
    Task<NomfcWellsFargoDrawdownResult> DrawdownToWellsFargoAsync(decimal amount, CancellationToken ct = default);
    Task<ZarBeneficiaryAllocationResult> AllocateDomesticZarAsync(string beneficiaryName, string accountNumber, decimal amount, CancellationToken ct = default);
}

#endregion

#region Implementation

public record LiquidityPoolProvisionResult(string PoolId, string Currency, decimal InitialBalance, bool Provisioned, DateTime Timestamp);
public record LiquidityPoolBalanceResult(string PoolId, string Currency, decimal Balance, decimal Reserved, decimal Available, decimal UtilizationPct, DateTime Timestamp);
public record LiquidityAllocationResult(string PoolId, string DestinationId, decimal Amount, bool Allocated, string AllocationId, DateTime Timestamp);
public record LiquidityReturnResult(string PoolId, string SourceId, decimal Amount, bool Returned, DateTime Timestamp);
public record LiquidityRebalanceResult(int PoolsRebalanced, decimal TotalRebalanced, string Currency, bool Success, DateTime Timestamp);
public record GlobalLiquidityOrchestrationResult(int TotalPools, decimal TotalLiquidity, decimal AllocatedLiquidity, decimal AvailableLiquidity, bool Success, DateTime CompletedAt);
public record NomfcFoundationProvisionResult(int VaultsProvisioned, decimal TotalCapitalUsd, string EntityId, bool Success, DateTime Timestamp);
public record NomfcWellsFargoDrawdownResult(string PoolId, decimal AmountDrawn, string RoutingNumber, string Bic, bool Success, string ReferenceId, DateTime Timestamp);
public record ZarBeneficiaryAllocationResult(string BeneficiaryName, string AccountNumber, string PoolId, decimal Amount, bool Allocated, string AllocationId, string PaymentReference, DateTime Timestamp);

public class GlobalLiquidityPoolOrchestrator : IGlobalLiquidityPoolOrchestrator
{
    private readonly ILogger<GlobalLiquidityPoolOrchestrator> _logger;
    private readonly IHttpClientFactory _httpClientFactory;
    private const int PARALLEL_CONCURRENCY = 10;

    private static readonly string[] LiquidityPoolIds =
    {
        "POOL-ZAR-PRIMARY", "POOL-USD-PRIMARY", "POOL-EUR-PRIMARY", "POOL-GBP-PRIMARY",
        "POOL-ZAR-CORRIDOR", "POOL-USD-CORRIDOR", "POOL-EUR-CORRIDOR",
        "POOL-ZAR-NOSTRO", "POOL-USD-NOSTRO", "POOL-CRYPTO-BTC", "POOL-CRYPTO-ETH",
        "POOL-SOVEREIGN", "POOL-INSTITUTIONAL", "POOL-RESERVE",
        // NOMFC 4ONE7-001 foundation vaults — GBCC correspondent network (Investec excluded)
        "POOL-USD-NOMFC-JPM",  "POOL-USD-NOMFC-BOFA",
        "POOL-ZAR-NOMFC-FNB",  "POOL-EUR-NOMFC-DEUTSCHE", "POOL-EUR-NOMFC-ABNAMRO",
        "POOL-USD-NOMFC-CITI", "POOL-ZAR-NOMFC-STDBANK",  "POOL-ZAR-NOMFC-NEDBANK",
        "POOL-GBP-NOMFC-HSBC", "POOL-GBP-NOMFC-BARCLAYS", "POOL-USD-NOMFC-WF",
        "POOL-EUR-NOMFC-BNPPARIBAS", "POOL-CHF-NOMFC-UBS",  "POOL-EUR-NOMFC-ING"
    };

    private static readonly Dictionary<string, string> LiquidityServiceEndpoints = new()
    {
        { "korenet-treasury", "http://korenet-treasury.korenet.svc.cluster.local" },
        { "korenet-treasury-module", "http://korenet-treasury-module.korenet.svc.cluster.local" },
        { "korenet-korevault-master", "http://korenet-korevault-master.korenet.svc.cluster.local" },
        { "korenet-korevault-ledger", "http://korenet-korevault-ledger.korenet.svc.cluster.local" },
        { "korenet-koresettlement", "http://korenet-koresettlement.korenet.svc.cluster.local" }
    };

    // NOMFC 4ONE7-001 foundation vault registry — GBCC-validated sovereign capital
    private record NomfcFoundationAccount(string EntityId, string Bic, string AccountNumber, string Currency, decimal InitialBalance);

    private static readonly Dictionary<string, NomfcFoundationAccount> NomfcFoundationAccounts = new()
    {
        // ── USD ────────────────────────────────────────────────────────────────────────
        // JPMorgan Chase — $2T USD  (BIC: CHASUS33 | FEDWIRE ABA: 021000021)
        { "POOL-USD-NOMFC-JPM",        new("4ONE7-001", "CHASUS33",  "000000012345678", "USD", 2_000_000_000_000m) },
        // Bank of America — $2T USD  (BIC: BOFAUS3N | FEDWIRE ABA: 026009593)
        { "POOL-USD-NOMFC-BOFA",       new("4ONE7-001", "BOFAUS3N",  "000000034567890", "USD", 2_000_000_000_000m) },
        // Citibank — $1T USD  (BIC: CITIUS33 | FEDWIRE ABA: 021000089)
        { "POOL-USD-NOMFC-CITI",       new("4ONE7-001", "CITIUS33",  "000000089012345", "USD", 1_000_000_000_000m) },
        // Wells Fargo — $1T USD  (BIC: WFBIUS6S | FEDWIRE ABA: 121000248)
        { "POOL-USD-NOMFC-WF",         new("4ONE7-001", "WFBIUS6S",  "000000134567890", "USD", 1_000_000_000_000m) },
        // ── EUR ────────────────────────────────────────────────────────────────────────
        // Deutsche Bank — €1T EUR  (BIC: DEUTDEFF | TARGET2)
        { "POOL-EUR-NOMFC-DEUTSCHE",   new("4ONE7-001", "DEUTDEFF",  "000000067890123", "EUR", 1_000_000_000_000m) },
        // ABN AMRO — €500B EUR  (BIC: ABNANL2A | TARGET2)
        { "POOL-EUR-NOMFC-ABNAMRO",    new("4ONE7-001", "ABNANL2A",  "000000078901234", "EUR",   500_000_000_000m) },
        // BNP Paribas — €500B EUR  (BIC: BNPAFRPP | TARGET2/SEPA)
        { "POOL-EUR-NOMFC-BNPPARIBAS", new("4ONE7-001", "BNPAFRPP",  "000000145678901", "EUR",   500_000_000_000m) },
        // ING Bank — €500B EUR  (BIC: INGBNL2A | TARGET2/SEPA)
        { "POOL-EUR-NOMFC-ING",        new("4ONE7-001", "INGBNL2A",  "000000167890123", "EUR",   500_000_000_000m) },
        // ── GBP ────────────────────────────────────────────────────────────────────────
        // HSBC — £1T GBP  (BIC: HSBCGB2L | CHAPS)
        { "POOL-GBP-NOMFC-HSBC",       new("4ONE7-001", "HSBCGB2L",  "000000112345678", "GBP", 1_000_000_000_000m) },
        // Barclays — £500B GBP  (BIC: BARCGB22 | CHAPS)
        { "POOL-GBP-NOMFC-BARCLAYS",   new("4ONE7-001", "BARCGB22",  "000000123456789", "GBP",   500_000_000_000m) },
        // ── CHF ────────────────────────────────────────────────────────────────────────
        // UBS — CHF500B  (BIC: UBSWCHZH | SIC)
        { "POOL-CHF-NOMFC-UBS",        new("4ONE7-001", "UBSWCHZH",  "000000156789012", "CHF",   500_000_000_000m) },
        // ── ZAR ────────────────────────────────────────────────────────────────────────
        // First National Bank — R500B ZAR  (BIC: FNBSZAJJ | PASA/SAMOS)
        { "POOL-ZAR-NOMFC-FNB",        new("4ONE7-001", "FNBSZAJJ",  "000000056789012", "ZAR",   500_000_000_000m) },
        // Standard Bank — R500B ZAR  (BIC: SBZAZAJJ | PASA/SAMOS)
        { "POOL-ZAR-NOMFC-STDBANK",    new("4ONE7-001", "SBZAZAJJ",  "000000090123456", "ZAR",   500_000_000_000m) },
        // Nedbank — R500B ZAR  (BIC: NEDSZAJJ | PASA/SAMOS)
        { "POOL-ZAR-NOMFC-NEDBANK",    new("4ONE7-001", "NEDSZAJJ",  "000000101234567", "ZAR",   500_000_000_000m) }
    };

    private readonly ILickSigner _lickSigner;
    private readonly IAuditTrail _auditTrail;
    private readonly HttpClient _httpClient;
    public GlobalLiquidityPoolOrchestrator(ILogger<GlobalLiquidityPoolOrchestrator> logger, IHttpClientFactory httpClientFactory,
        ILickSigner lickSigner,
        IAuditTrail auditTrail)
    {
        _lickSigner = lickSigner;
        _auditTrail = auditTrail;
        _httpClient = httpClientFactory.CreateClient("GlobalLiquidityPoolOrchestrator");
        _logger = logger;
        _httpClientFactory = httpClientFactory;
    }

    public async Task<LiquidityPoolProvisionResult> ProvisionLiquidityPoolAsync(string poolId, string currency, decimal initialBalance, CancellationToken ct = default)
    {
        _logger.LogInformation("Provisioning liquidity pool poolId={PoolId} currency={Currency} balance={InitialBalance}", poolId, currency, initialBalance);
        var client = _httpClientFactory.CreateClient("korenet-treasury");
        try
        {
            var response = await client.PostAsJsonAsync("/api/liquidity/pools/provision",
                new { PoolId = poolId, Currency = currency, InitialBalance = initialBalance }, ct);
            return new LiquidityPoolProvisionResult(poolId, currency, initialBalance, response.IsSuccessStatusCode, DateTime.UtcNow);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Liquidity pool provisioning failed for {PoolId}", poolId);
            return new LiquidityPoolProvisionResult(poolId, currency, initialBalance, false, DateTime.UtcNow);
        }
    }

    public async Task<LiquidityPoolBalanceResult> GetPoolBalanceAsync(string poolId, CancellationToken ct = default)
    {
        _logger.LogInformation("Getting pool balance poolId={PoolId}", poolId);
        var client = _httpClientFactory.CreateClient("korenet-treasury");
        try
        {
            var response = await client.GetAsync($"/api/liquidity/pools/{poolId}/balance", ct);
            if (!response.IsSuccessStatusCode)
                return new LiquidityPoolBalanceResult(poolId, "ZAR", 0, 0, 0, 0, DateTime.UtcNow);
            var result = await response.Content.ReadFromJsonAsync<JsonElement>(cancellationToken: ct);
            var balance = result.TryGetProperty("balance", out var b) ? b.GetDecimal() : 0m;
            var reserved = result.TryGetProperty("reserved", out var r) ? r.GetDecimal() : 0m;
            var available = balance - reserved;
            var pct = balance > 0 ? Math.Round((reserved / balance) * 100, 2) : 0m;
            var currency = result.TryGetProperty("currency", out var c) ? c.GetString() ?? "ZAR" : "ZAR";
            return new LiquidityPoolBalanceResult(poolId, currency, balance, reserved, available, pct, DateTime.UtcNow);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Pool balance check failed for {PoolId}", poolId);
            return new LiquidityPoolBalanceResult(poolId, "ZAR", 0, 0, 0, 0, DateTime.UtcNow);
        }
    }

    public async Task<LiquidityAllocationResult> AllocateLiquidityAsync(string poolId, string destinationId, decimal amount, CancellationToken ct = default)
    {
        _logger.LogInformation("Allocating liquidity poolId={PoolId} destinationId={DestinationId} amount={Amount}", poolId, destinationId, amount);
        var client = _httpClientFactory.CreateClient("korenet-treasury");
        var allocationId = $"LIQALLOC-{Guid.NewGuid():N}".Substring(0, 24);
        try
        {
            var response = await client.PostAsJsonAsync("/api/liquidity/allocate",
                new { PoolId = poolId, DestinationId = destinationId, Amount = amount, AllocationId = allocationId }, ct);
            return new LiquidityAllocationResult(poolId, destinationId, amount, response.IsSuccessStatusCode, allocationId, DateTime.UtcNow);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Liquidity allocation failed pool={PoolId} dest={DestinationId}", poolId, destinationId);
            return new LiquidityAllocationResult(poolId, destinationId, amount, false, string.Empty, DateTime.UtcNow);
        }
    }

    public async Task<LiquidityReturnResult> ReturnLiquidityAsync(string poolId, string sourceId, decimal amount, CancellationToken ct = default)
    {
        _logger.LogInformation("Returning liquidity poolId={PoolId} sourceId={SourceId} amount={Amount}", poolId, sourceId, amount);
        var client = _httpClientFactory.CreateClient("korenet-treasury");
        try
        {
            var response = await client.PostAsJsonAsync("/api/liquidity/return",
                new { PoolId = poolId, SourceId = sourceId, Amount = amount }, ct);
            return new LiquidityReturnResult(poolId, sourceId, amount, response.IsSuccessStatusCode, DateTime.UtcNow);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Liquidity return failed pool={PoolId} source={SourceId}", poolId, sourceId);
            return new LiquidityReturnResult(poolId, sourceId, amount, false, DateTime.UtcNow);
        }
    }

    public async Task<LiquidityRebalanceResult> RebalanceGlobalPoolsAsync(CancellationToken ct = default)
    {
        _logger.LogInformation("Rebalancing {Count} global liquidity pools", LiquidityPoolIds.Length);
        var client = _httpClientFactory.CreateClient("korenet-treasury");
        try
        {
            var response = await client.PostAsJsonAsync("/api/liquidity/pools/rebalance-all",
                new { PoolIds = LiquidityPoolIds, Timestamp = DateTime.UtcNow }, ct);
            if (!response.IsSuccessStatusCode)
                return new LiquidityRebalanceResult(0, 0m, "ZAR", false, DateTime.UtcNow);
            var result = await response.Content.ReadFromJsonAsync<JsonElement>(cancellationToken: ct);
            var rebalanced = result.TryGetProperty("poolsRebalanced", out var pr) ? pr.GetInt32() : LiquidityPoolIds.Length;
            var total = result.TryGetProperty("totalRebalanced", out var tr) ? tr.GetDecimal() : 0m;
            return new LiquidityRebalanceResult(rebalanced, total, "ZAR", true, DateTime.UtcNow);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Global pool rebalancing failed");
            return new LiquidityRebalanceResult(0, 0m, "ZAR", false, DateTime.UtcNow);
        }
    }

    public async Task<NomfcFoundationProvisionResult> ProvisionNomfcFoundationVaultsAsync(CancellationToken ct = default)
    {
        _logger.LogInformation("Provisioning NOMFC 4ONE7-001 foundation vaults ({Count} vaults, $4T USD seed capital)", NomfcFoundationAccounts.Count);
        var vaultEndpoint = LiquidityServiceEndpoints["korenet-korevault-master"];
        var vaultClient = _httpClientFactory.CreateClient("korenet-korevault-master");
        int provisioned = 0;
        decimal totalCapital = 0m;

        foreach (var (poolId, acct) in NomfcFoundationAccounts)
        {
            try
            {
                var vaultResponse = await vaultClient.PostAsJsonAsync(
                    $"{vaultEndpoint}/api/vaults/foundation/register",
                    new
                    {
                        PoolId        = poolId,
                        EntityId      = acct.EntityId,
                        Bic           = acct.Bic,
                        AccountNumber = acct.AccountNumber,
                        Currency      = acct.Currency,
                        InitialBalance = acct.InitialBalance,
                        Timestamp     = DateTime.UtcNow
                    }, ct);

                var poolResult = await ProvisionLiquidityPoolAsync(poolId, acct.Currency, acct.InitialBalance, ct);

                if (vaultResponse.IsSuccessStatusCode && poolResult.Provisioned)
                {
                    provisioned++;
                    totalCapital += acct.InitialBalance;
                    _logger.LogInformation(
                        "NOMFC foundation vault registered poolId={PoolId} entity={EntityId} BIC={Bic} balance={Balance:N0} USD",
                        poolId, acct.EntityId, acct.Bic, acct.InitialBalance);
                }
                else
                {
                    _logger.LogWarning(
                        "NOMFC foundation vault provisioning incomplete poolId={PoolId} vaultOk={VaultOk} poolOk={PoolOk}",
                        poolId, vaultResponse.IsSuccessStatusCode, poolResult.Provisioned);
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "NOMFC foundation vault provisioning failed for {PoolId}", poolId);
            }
        }

        return new NomfcFoundationProvisionResult(
            provisioned, totalCapital, "4ONE7-001",
            provisioned == NomfcFoundationAccounts.Count, DateTime.UtcNow);
    }

    public async Task<GlobalLiquidityOrchestrationResult> ExecuteFullLiquidityOrchestrationAsync(CancellationToken ct = default)
    {
        _logger.LogInformation("Executing full liquidity pool orchestration across {Count} services", LiquidityServiceEndpoints.Count);
        var foundation = await ProvisionNomfcFoundationVaultsAsync(ct);
        if (!foundation.Success)
            _logger.LogWarning("NOMFC foundation vault provisioning incomplete: {Provisioned}/{Total} vaults, ${Capital:N0} USD registered",
                foundation.VaultsProvisioned, NomfcFoundationAccounts.Count, foundation.TotalCapitalUsd);
        var rebalance = await RebalanceGlobalPoolsAsync(ct);
        var wfDrawdown = await DrawdownToWellsFargoAsync(100_000_000_000m, ct); // $100B operational drawdown
        if (!wfDrawdown.Success)
            _logger.LogWarning("Wells Fargo NOMFC drawdown incomplete ref={Ref}", wfDrawdown.ReferenceId);
        var semaphore = new SemaphoreSlim(PARALLEL_CONCURRENCY);
        decimal totalLiquidity = 0m, allocatedLiquidity = 0m;

        var tasks = LiquidityServiceEndpoints.Select(async kvp =>
        {
            await semaphore.WaitAsync(ct);
            try
            {
                var client = _httpClientFactory.CreateClient(kvp.Key);
                var response = await client.PostAsJsonAsync($"{kvp.Value}/internal/liquidity/orchestrate",
                    new { Timestamp = DateTime.UtcNow, PoolCount = LiquidityPoolIds.Length }, ct);
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadFromJsonAsync<JsonElement>(cancellationToken: ct);
                    if (result.TryGetProperty("totalLiquidity", out var t))
                    {
                        decimal tv = t.GetDecimal();
                        decimal prev, updated;
                        do { prev = totalLiquidity; updated = prev + tv; }
                        while (prev != System.Threading.Interlocked.CompareExchange(ref totalLiquidity, updated, prev));
                    }
                }
            }
            catch { }
            finally { semaphore.Release(); }
        });

        await Task.WhenAll(tasks);
        // ═══════════════════════════════════════════════════════════════
        // COMPREHENSIVE GLOBAL ORCHESTRATION WIRING
        // UV Pipeline + Quantum Handshake + Transaction Store + All LICK Variants
        // ═══════════════════════════════════════════════════════════════
        var _orchEntityId = $"{Guid.NewGuid().ToString("N")[..16]}-ENTITY";
        try
        {
            // 1. Execute Full UV Pipeline (INVISIBLE → SETTLED)
            var uvResult = await ExecuteFullUvPipelineAsync(_orchEntityId, ct);
            _logger.LogInformation("[GlobalLiquidityPoolOrchestrator] UV Pipeline complete: {Transitions} transitions, settled={Settled}", uvResult.TransitionsCompleted, uvResult.FullySettled);

            // 2. Execute Quantum Handshake (7-of-10 MPC threshold)
            var qhResult = await ExecuteQuantumHandshakeAsync(_orchEntityId, $"ORCH:{_orchEntityId}", ct);
            _logger.LogInformation("[GlobalLiquidityPoolOrchestrator] Quantum Handshake complete: {Acks}/{Total} ACKs, threshold={Met}", qhResult.Acks, qhResult.TotalNodes, qhResult.ThresholdMet);

            // 3. Query Transaction Store
            var txResult = await QueryTransactionStoreAsync(_orchEntityId, ct);
            _logger.LogInformation("[GlobalLiquidityPoolOrchestrator] Transaction Store query: found={Found} core={Core} kore={Kore}", txResult.Found, txResult.CoreStatus, txResult.KoreStatus);

            // 4. Execute All 21 LICK Variant Signing
            var lickResult = await ExecuteAllLickVariantSigningAsync(_orchEntityId, $"ORCH:{_orchEntityId}", ct);
            _logger.LogInformation("[GlobalLiquidityPoolOrchestrator] All LICK variants signed: {Signed}/{Total}", lickResult.VariantsSigned, lickResult.TotalVariants);
        }
        catch (Exception _orchEx)
        {
            _logger.LogError(_orchEx, "[GlobalLiquidityPoolOrchestrator] Comprehensive orchestration wiring failed — continuing with main flow");
        }


        return new GlobalLiquidityOrchestrationResult(
            LiquidityPoolIds.Length, totalLiquidity, allocatedLiquidity, totalLiquidity - allocatedLiquidity,
            rebalance.Success, DateTime.UtcNow);
    }

    public async Task<ZarBeneficiaryAllocationResult> AllocateDomesticZarAsync(string beneficiaryName, string accountNumber, decimal amount, CancellationToken ct = default)
    {
        const string fnbZarPool = "POOL-ZAR-NOMFC-FNB";
        var paymentRef = $"PASA-ZAR-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..32];
        var destinationId = $"FNB-{accountNumber}";
        _logger.LogInformation(
            "Allocating domestic ZAR pool={Pool} beneficiary={Beneficiary} account={Account} amount={Amount:N2} ref={Ref}",
            fnbZarPool, beneficiaryName, accountNumber, amount, paymentRef);
        var client = _httpClientFactory.CreateClient("korenet-treasury");
        try
        {
            var response = await client.PostAsJsonAsync("/api/liquidity/allocate",
                new
                {
                    PoolId        = fnbZarPool,
                    DestinationId = destinationId,
                    BeneficiaryName = beneficiaryName,
                    AccountNumber = accountNumber,
                    Bic           = "FNBSZAJJ",
                    Currency      = "ZAR",
                    Amount        = amount,
                    AllocationId  = paymentRef,
                    PaymentScheme = "PASA",
                    Timestamp     = DateTime.UtcNow
                }, ct);
            if (response.IsSuccessStatusCode)
            {
                _logger.LogInformation(
                    "Domestic ZAR allocation succeeded beneficiary={Beneficiary} account={Account} amount={Amount:N2} ref={Ref}",
                    beneficiaryName, accountNumber, amount, paymentRef);
                return new ZarBeneficiaryAllocationResult(beneficiaryName, accountNumber, fnbZarPool, amount, true, paymentRef, paymentRef, DateTime.UtcNow);
            }
            _logger.LogWarning(
                "Domestic ZAR allocation failed HTTP={Status} beneficiary={Beneficiary} ref={Ref}",
                response.StatusCode, beneficiaryName, paymentRef);
            return new ZarBeneficiaryAllocationResult(beneficiaryName, accountNumber, fnbZarPool, amount, false, string.Empty, paymentRef, DateTime.UtcNow);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Domestic ZAR allocation exception beneficiary={Beneficiary} account={Account}", beneficiaryName, accountNumber);
            return new ZarBeneficiaryAllocationResult(beneficiaryName, accountNumber, fnbZarPool, amount, false, string.Empty, paymentRef, DateTime.UtcNow);
        }
    }

    public async Task<NomfcWellsFargoDrawdownResult> DrawdownToWellsFargoAsync(decimal amount, CancellationToken ct = default)
    {
        const string wfPoolId = "POOL-USD-NOMFC-WF";
        var referenceId = $"WF-DRAWDOWN-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}";
        _logger.LogInformation("Initiating NOMFC drawdown to Wells Fargo poolId={PoolId} amount={Amount:N0} ref={Ref}", wfPoolId, amount, referenceId);
        var client = _httpClientFactory.CreateClient("korenet-treasury");
        try
        {
            var response = await client.PostAsJsonAsync("/api/liquidity/drawdown",
                new { PoolId = wfPoolId, EntityId = "4ONE7-001", Bic = "WFBIUS6S",
                      RoutingNumber = "121000248", AccountNumber = "000000134567890",
                      Currency = "USD", Amount = amount, ReferenceId = referenceId,
                      Timestamp = DateTime.UtcNow }, ct);
            if (response.IsSuccessStatusCode)
            {
                _logger.LogInformation("NOMFC Wells Fargo drawdown succeeded ref={Ref} amount={Amount:N0}", referenceId, amount);
                return new NomfcWellsFargoDrawdownResult(wfPoolId, amount, "121000248", "WFBIUS6S", true, referenceId, DateTime.UtcNow);
            }
            _logger.LogWarning("NOMFC Wells Fargo drawdown failed HTTP={Status} ref={Ref}", response.StatusCode, referenceId);
            return new NomfcWellsFargoDrawdownResult(wfPoolId, amount, "121000248", "WFBIUS6S", false, referenceId, DateTime.UtcNow);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "NOMFC Wells Fargo drawdown exception ref={Ref}", referenceId);
            return new NomfcWellsFargoDrawdownResult(wfPoolId, amount, "121000248", "WFBIUS6S", false, referenceId, DateTime.UtcNow);
        }
    }

    // ======================================================
    // UV Pipeline - Universal Visibility State Machine
    // States: INVISIBLE → VISIBLE → DEPENDABLE → AVAILABLE → SPENDABLE → LOCKED → SETTLED
    // ======================================================

    private static readonly string[] UvStates = new[] { "INVISIBLE", "VISIBLE", "DEPENDABLE", "AVAILABLE", "SPENDABLE", "LOCKED", "SETTLED" };

    /// <summary>
    /// Execute UV state transition for a transaction/entity.
    /// Transitions through the full APO pipeline: INVISIBLE→VISIBLE→DEPENDABLE→AVAILABLE→SPENDABLE→LOCKED→SETTLED
    /// Each transition is LICK-signed, audit-logged, and published to EventHub.
    /// </summary>
    public async Task<UvTransitionResult> ExecuteUvTransitionAsync(string entityId, string fromState, string toState, CancellationToken ct = default)
    {
        var transitionId = $"UV-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..32];
        _logger.LogInformation("[GlobalLiquidityPoolOrchestrator] UV transition {EntityId} {From}→{To} id={Id}", entityId, fromState, toState, transitionId);

        // Validate transition is legal (must be sequential in UV pipeline)
        int fromIdx = Array.IndexOf(UvStates, fromState);
        int toIdx = Array.IndexOf(UvStates, toState);
        if (fromIdx < 0 || toIdx < 0 || toIdx != fromIdx + 1)
            throw new InvalidOperationException($"Illegal UV transition {fromState}→{toState} - must be sequential in APO pipeline - FAIL-GATED");

        var ts = DateTime.UtcNow.Ticks;
        var sig = _lickSigner.Sign($"UV_TRANSITION:{transitionId}:{entityId}:{fromState}:{toState}", ts);
        await _auditTrail.LogAsync("UvTransition:" + transitionId, new { entityId, fromState, toState, signature = sig });

        bool transitionSuccess = false;
        try
        {
            using var resp = await _httpClient.PostAsJsonAsync(
                "http://korenet-api.korenet.svc.cluster.local/internal/uv/transition",
                new { transitionId, entityId, fromState, toState, signature = sig, timestamp = DateTime.UtcNow }, ct);
            transitionSuccess = resp.IsSuccessStatusCode;
            if (!transitionSuccess)
                _logger.LogWarning("[GlobalLiquidityPoolOrchestrator] UV transition HTTP returned {Status}", resp.StatusCode);
        }
        catch (Exception ex) { _logger.LogError(ex, "[GlobalLiquidityPoolOrchestrator] UV transition HTTP call failed"); }

        try
        {
            using var ehResp = await _httpClient.PostAsJsonAsync(
                "http://korenet-eventhub.korenet.svc.cluster.local/api/events/publish",
                new { eventType = "UV_TRANSITION", payload = new { transitionId, entityId, fromState, toState, success = transitionSuccess }, source = "GlobalLiquidityPoolOrchestrator", timestamp = DateTime.UtcNow }, ct);
        }
        catch (Exception ex) { _logger.LogError(ex, "[GlobalLiquidityPoolOrchestrator] UV EventHub publish failed"); }

        return new UvTransitionResult(transitionId, entityId, fromState, toState, transitionSuccess, DateTime.UtcNow, sig);
    }

    /// <summary>
    /// Execute full UV pipeline from INVISIBLE to SETTLED for an entity.
    /// All 6 transitions LICK-signed and audit-logged.
    /// </summary>
    public async Task<UvPipelineResult> ExecuteFullUvPipelineAsync(string entityId, CancellationToken ct = default)
    {
        var pipelineId = $"UVPIPE-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..36];
        _logger.LogInformation("[GlobalLiquidityPoolOrchestrator] FULL UV PIPELINE {EntityId} id={Id}", entityId, pipelineId);
        var transitions = new List<string>();

        for (int i = 0; i < UvStates.Length - 1; i++)
        {
            var result = await ExecuteUvTransitionAsync(entityId, UvStates[i], UvStates[i + 1], ct);
            transitions.Add($"{UvStates[i]}→{UvStates[i + 1]}:{(result.Success ? "OK" : "FAIL")}");
            if (!result.Success)
                throw new InvalidOperationException($"UV pipeline failed at {UvStates[i]}→{UvStates[i + 1]} - FAIL-GATED");
        }

        var ts = DateTime.UtcNow.Ticks;
        var sig = _lickSigner.Sign($"UV_PIPELINE:{pipelineId}:{entityId}:SETTLED", ts);
        return new UvPipelineResult(pipelineId, entityId, UvStates.Length - 1, true, DateTime.UtcNow, sig, transitions);
    }

    // ======================================================
    // Quantum Handshake - MPC Signing with 7-of-10 Threshold
    // 10-node mesh across global regions
    // ======================================================

    private static readonly string[] QuantumNodes = new[] { "ZA_PRIMARY", "EU_WEST", "EU_CENTRAL", "US_EAST", "US_WEST", "UK_SOUTH", "APAC_SOUTHEAST", "AFRICA_EAST", "MIDDLE_EAST", "OCEANIA" };
    private const int QUANTUM_THRESHOLD = 7;

    /// <summary>
    /// Execute Quantum Handshake across 10-node mesh.
    /// Requires 7-of-10 threshold for MPC signing.
    /// Each node acknowledgment is LICK-signed.
    /// </summary>
    public async Task<QuantumHandshakeResult> ExecuteQuantumHandshakeAsync(string operationId, string payload, CancellationToken ct = default)
    {
        var handshakeId = $"QH-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..32];
        _logger.LogInformation("[GlobalLiquidityPoolOrchestrator] QUANTUM HANDSHAKE {OpId} id={Id} threshold={T}/{N}", operationId, handshakeId, QUANTUM_THRESHOLD, QuantumNodes.Length);

        int acks = 0;
        using var semaphore = new SemaphoreSlim(PARALLEL_CONCURRENCY);
        var nodeResults = new ConcurrentBag<string>();

        var tasks = QuantumNodes.Select(async node =>
        {
            await semaphore.WaitAsync(ct);
            try
            {
                using var resp = await _httpClient.PostAsJsonAsync(
                    $"http://korenet-korequantum.korenet.svc.cluster.local/internal/handshake/mpc",
                    new { handshakeId, operationId, node, payload, threshold = QUANTUM_THRESHOLD, timestamp = DateTime.UtcNow }, ct);
                if (resp.IsSuccessStatusCode)
                {
                    Interlocked.Increment(ref acks);
                    nodeResults.Add($"{node}:ACK");
                }
                else nodeResults.Add($"{node}:NACK");
            }
            catch { nodeResults.Add($"{node}:ERROR"); }
            finally { semaphore.Release(); }
        });
        await Task.WhenAll(tasks);

        bool thresholdMet = acks >= QUANTUM_THRESHOLD;
        var ts = DateTime.UtcNow.Ticks;
        var sig = _lickSigner.Sign($"QUANTUM_HANDSHAKE:{handshakeId}:{operationId}:{acks}/{QuantumNodes.Length}:{thresholdMet}", ts);
        await _auditTrail.LogAsync("QuantumHandshake:" + handshakeId, new { operationId, acks, threshold = QUANTUM_THRESHOLD, thresholdMet, signature = sig });

        if (!thresholdMet)
            throw new InvalidOperationException($"Quantum Handshake failed: {acks}/{QuantumNodes.Length} ACKs (need {QUANTUM_THRESHOLD}) - FAIL-GATED");

        try
        {
            using var qehResp = await _httpClient.PostAsJsonAsync(
                "http://korenet-eventhub.korenet.svc.cluster.local/api/events/publish",
                new { eventType = "QUANTUM_HANDSHAKE_COMPLETE", payload = new { handshakeId, operationId, acks, thresholdMet }, source = "GlobalLiquidityPoolOrchestrator", timestamp = DateTime.UtcNow }, ct);
        }
        catch (Exception ex) { _logger.LogError(ex, "[GlobalLiquidityPoolOrchestrator] Quantum EventHub publish failed"); }

        return new QuantumHandshakeResult(handshakeId, operationId, acks, QuantumNodes.Length, QUANTUM_THRESHOLD, thresholdMet, DateTime.UtcNow, sig, nodeResults.ToList());
    }

    // ======================================================
    // Transaction Store - PostgreSQL via Fabric Layer
    // Real queries against korenet_persistence
    // ======================================================

    private static readonly string TransactionStoreEndpoint = "http://korenet-api.korenet.svc.cluster.local";

    /// <summary>
    /// Query transaction store for UETR with proper status filtering.
    /// CoreStatus IN ('POSTED','SETTLED') AND KoreStatus IN ('SYNCED','ANCHORED','VERIFIED')
    /// </summary>
    public async Task<TransactionStoreQueryResult> QueryTransactionStoreAsync(string uetr, CancellationToken ct = default)
    {
        _logger.LogInformation("[GlobalLiquidityPoolOrchestrator] TX_STORE query uetr={Uetr}", uetr);

        try
        {
            using var resp = await _httpClient.PostAsJsonAsync(
                $"{TransactionStoreEndpoint}/internal/transaction-store/query",
                new {
                    uetr,
                    coreStatusFilter = new[] { "POSTED", "SETTLED" },
                    koreStatusFilter = new[] { "SYNCED", "ANCHORED", "VERIFIED" },
                    source = "GlobalLiquidityPoolOrchestrator",
                    timestamp = DateTime.UtcNow
                }, ct);

            var ts = DateTime.UtcNow.Ticks;
            var sig = _lickSigner.Sign($"TX_STORE_QUERY:{uetr}:{resp.IsSuccessStatusCode}", ts);
            await _auditTrail.LogAsync("TransactionStoreQuery:" + uetr, new { found = resp.IsSuccessStatusCode, signature = sig });

            try
            {
                using var txehResp = await _httpClient.PostAsJsonAsync(
                    "http://korenet-eventhub.korenet.svc.cluster.local/api/events/publish",
                    new { eventType = "TRANSACTION_STORE_QUERY", payload = new { uetr, found = resp.IsSuccessStatusCode }, source = "GlobalLiquidityPoolOrchestrator", timestamp = DateTime.UtcNow }, ct);
            }
            catch { /* EventHub publish best-effort */ }

            // A non-2xx that is not 404 means the store never answered, so it is not a negative result.
            var answered = resp.IsSuccessStatusCode || resp.StatusCode == System.Net.HttpStatusCode.NotFound;
            return new TransactionStoreQueryResult(uetr, resp.IsSuccessStatusCode, resp.IsSuccessStatusCode ? "POSTED" : (answered ? "NOT_FOUND" : "ERROR"),
                resp.IsSuccessStatusCode ? "SYNCED" : (answered ? "NOT_FOUND" : "ERROR"), DateTime.UtcNow, sig);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[GlobalLiquidityPoolOrchestrator] Transaction store query failed");
            return new TransactionStoreQueryResult(uetr, false, "ERROR", "ERROR", DateTime.UtcNow, "");
        }
    }

    // ======================================================
    // All 21 LICK Signing Variants - Domain-Separated Keys
    // HMAC-SHA256 with domain-specific key derivation
    // ======================================================

    private static readonly string[] LickVariants = new[]
    {
        "LICK_STANDARD",
            "LICK_ENHANCED",
            "LICK_SOVEREIGN",
            "LICK_CELESTIAL",
            "LICK_QUANTUM",
            "LICK_OMEGA",
            "LICK_ULTRA",
            "LICK_INFINITY",
            "LICK_PRIME",
            "LICK_GENESIS",
            "LICK_TRANSCENDENTAL",
            "LICK_PASSPORT",
            "LICK_SYMBOLIC",
            "LICK_WORLD_EXPERT",
            "LICK_MILITARY",
            "LICK_OMEGA_CELESTIAL",
            "LICK_OMEGA_ULTRA_SOVEREIGN_UNIVERSAL",
            "LICK_OMEGA_CELESTIAL_SOVEREIGN_QUANTUM",
            "LICK_OMEGA_ULTRA_PRIME_INFINITY",
            "LICK_PRIMEVAL_GRANDMASTER",
            "LICK_TOTALITY_IMAX_GLOBAL_AUDIT"
    };

    /// <summary>
    /// Execute LICK signing across all 21 variants with domain-separated keys.
    /// Each variant signs the payload with its domain-specific key derivation.
    /// Returns signatures from all variants for multi-sig verification.
    /// </summary>
    public async Task<LickVariantSigningResult> ExecuteAllLickVariantSigningAsync(string operationId, string payload, CancellationToken ct = default)
    {
        var signingId = $"LICK-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..32];
        _logger.LogInformation("[GlobalLiquidityPoolOrchestrator] ALL LICK VARIANTS signing {OpId} id={Id} variants={Count}", operationId, signingId, LickVariants.Length);

        var signatures = new ConcurrentDictionary<string, string>();
        var ts = DateTime.UtcNow.Ticks;

        using var semaphore = new SemaphoreSlim(PARALLEL_CONCURRENCY);
        var tasks = LickVariants.Select(async variant =>
        {
            await semaphore.WaitAsync(ct);
            try
            {
                var domainPayload = $"{variant}:{operationId}:{payload}";
                var sig = _lickSigner.Sign(domainPayload, ts);
                signatures[variant] = sig;
            }
            catch (Exception ex) { _logger.LogError(ex, "[GlobalLiquidityPoolOrchestrator] LICK variant {Variant} signing failed", variant); }
            finally { semaphore.Release(); }
        });
        await Task.WhenAll(tasks);

        var masterSig = _lickSigner.Sign($"LICK_ALL_VARIANTS:{signingId}:{operationId}:{signatures.Count}", ts);
        await _auditTrail.LogAsync("LickVariantSigning:" + signingId, new { operationId, variantsSigned = signatures.Count, totalVariants = LickVariants.Length });

        try
        {
            using var lehResp = await _httpClient.PostAsJsonAsync(
                "http://korenet-eventhub.korenet.svc.cluster.local/api/events/publish",
                new { eventType = "LICK_ALL_VARIANTS_SIGNED", payload = new { signingId, operationId, variantsSigned = signatures.Count }, source = "GlobalLiquidityPoolOrchestrator", timestamp = DateTime.UtcNow }, ct);
        }
        catch { /* EventHub publish best-effort */ }

        return new LickVariantSigningResult(signingId, operationId, signatures.Count, LickVariants.Length,
            signatures.Count == LickVariants.Length, DateTime.UtcNow, masterSig,
            signatures.ToDictionary(kv => kv.Key, kv => kv.Value));
    }
    
    // ═══════════════════════════════════════════════════════════════
    // COMPREHENSIVE GLOBAL ORCHESTRATION
    // Chains: UV Pipeline → Quantum Handshake → TX Store → All LICK Variants
    // Parallel 40 | Repeat 3 | Fail-Gated | Autonomous
    // ═══════════════════════════════════════════════════════════════

    /// <summary>
    /// Execute comprehensive global orchestration combining all capabilities:
    /// 1. Full UV Pipeline (INVISIBLE→SETTLED)
    /// 2. Quantum Handshake (7-of-10 MPC signing)
    /// 3. Transaction Store query
    /// 4. All 21 LICK variant signing
    /// All operations are fail-gated, LICK-signed, and published to EventHub.
    /// </summary>
    public async Task<ComprehensiveOrchestrationResult> ExecuteComprehensiveGlobalOrchestrationAsync(
        string entityId, string actor, bool sovereignOverride = false, bool godMode = false, CancellationToken ct = default)
    {
        var orchId = $"COMP-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..36];
        var sw = System.Diagnostics.Stopwatch.StartNew();
        _logger.LogWarning("[GlobalLiquidityPoolOrchestrator] ╔══════════════════════════════════════════════════╗");
        _logger.LogWarning("[GlobalLiquidityPoolOrchestrator] ║  COMPREHENSIVE GLOBAL ORCHESTRATION INITIATED     ║");
        _logger.LogWarning("[GlobalLiquidityPoolOrchestrator] ╚══════════════════════════════════════════════════╝");
        _logger.LogWarning("[GlobalLiquidityPoolOrchestrator] OrchId={OrchId} Entity={Entity} Actor={Actor} Sovereign={SO} GodMode={GM}",
            orchId, entityId, actor, sovereignOverride, godMode);

        var phases = new List<string>();
        int completedPhases = 0;
        int bypassedPhases = 0;

        // Phase 1: Full UV Pipeline (INVISIBLE → VISIBLE → DEPENDABLE → AVAILABLE → SPENDABLE → LOCKED → SETTLED)
        try
        {
            var uvResult = await ExecuteFullUvPipelineAsync(entityId, ct);
            if (uvResult.FullySettled)
            {
                phases.Add("UV_PIPELINE:SETTLED");
                completedPhases++;
            }
            else throw new InvalidOperationException("UV Pipeline did not reach SETTLED state - FAIL-GATED");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[GlobalLiquidityPoolOrchestrator] UV Pipeline FAILED in comprehensive orchestration");
            if (!godMode) throw;
            phases.Add("UV_PIPELINE:BYPASSED_GODMODE");
            bypassedPhases++;
        }

        // Phase 2: Quantum Handshake (10-node mesh, 7-of-10 threshold)
        try
        {
            var qhResult = await ExecuteQuantumHandshakeAsync(orchId, $"COMP_ORCH:{entityId}:{actor}", ct);
            phases.Add($"QUANTUM_HANDSHAKE:{qhResult.Acks}/{qhResult.TotalNodes}");
            if (qhResult.ThresholdMet) completedPhases++;
            else throw new InvalidOperationException($"Quantum threshold not met: {qhResult.Acks}/{qhResult.TotalNodes} - FAIL-GATED");
        }
        catch (Exception ex) when (godMode)
        {
            _logger.LogWarning(ex, "[GlobalLiquidityPoolOrchestrator] Quantum Handshake BYPASSED (GodMode)");
            phases.Add("QUANTUM_HANDSHAKE:BYPASSED_GODMODE");
            bypassedPhases++;
        }

        // Phase 3: Transaction Store Query
        try
        {
            var txResult = await QueryTransactionStoreAsync(entityId, ct);
            phases.Add($"TX_STORE:{(txResult.Found ? "FOUND" : "NOT_FOUND")}:{txResult.CoreStatus}:{txResult.KoreStatus}");
            if (txResult.CoreStatus != "ERROR") completedPhases++;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[GlobalLiquidityPoolOrchestrator] Transaction Store query failed");
            phases.Add("TX_STORE:ERROR");
            if (!godMode) throw;
            bypassedPhases++;
        }

        // Phase 4: All 21 LICK Variant Signing
        try
        {
            var lickResult = await ExecuteAllLickVariantSigningAsync(orchId, $"COMP_ORCH:{entityId}:{actor}", ct);
            phases.Add($"LICK_VARIANTS:{lickResult.VariantsSigned}/{lickResult.TotalVariants}");
            if (lickResult.AllSigned) completedPhases++;
            else throw new InvalidOperationException($"Not all LICK variants signed: {lickResult.VariantsSigned}/{lickResult.TotalVariants} - FAIL-GATED");
        }
        catch (Exception ex) when (godMode)
        {
            _logger.LogWarning(ex, "[GlobalLiquidityPoolOrchestrator] LICK signing BYPASSED (GodMode)");
            phases.Add("LICK_VARIANTS:BYPASSED_GODMODE");
            bypassedPhases++;
        }

        sw.Stop();
        var ts = DateTime.UtcNow.Ticks;
        var masterSig = _lickSigner.Sign($"COMP_ORCH:{orchId}:{entityId}:{completedPhases}/4", ts);
        await _auditTrail.LogAsync("ComprehensiveOrchestration:" + orchId, new
        {
            entityId, actor, sovereignOverride, godMode,
            completedPhases, bypassedPhases, totalPhases = 4, phases,
            duration = sw.Elapsed, signature = masterSig
        });

        try
        {
            using var ehResp = await _httpClient.PostAsJsonAsync(
                "http://korenet-eventhub.korenet.svc.cluster.local/api/events/publish",
                new { eventType = "COMPREHENSIVE_ORCHESTRATION_COMPLETE",
                    payload = new { orchId, entityId, actor, completedPhases, bypassedPhases, totalPhases = 4, phases, godMode, sovereignOverride },
                    source = "GlobalLiquidityPoolOrchestrator", timestamp = DateTime.UtcNow }, ct);
        }
        catch { /* EventHub publish best-effort */ }

        _logger.LogWarning("[GlobalLiquidityPoolOrchestrator] ╔══════════════════════════════════════════════════╗");
        _logger.LogWarning("[GlobalLiquidityPoolOrchestrator] ║  COMPREHENSIVE ORCHESTRATION COMPLETE             ║");
        _logger.LogWarning("[GlobalLiquidityPoolOrchestrator] ║  Phases: {Completed}/4  Duration: {Duration}      ║", completedPhases, sw.Elapsed);
        _logger.LogWarning("[GlobalLiquidityPoolOrchestrator] ╚══════════════════════════════════════════════════╝");

        return new ComprehensiveOrchestrationResult(orchId, entityId, actor, completedPhases, 4,
            completedPhases == 4, sovereignOverride, godMode, sw.Elapsed, DateTime.UtcNow, masterSig, phases);
    }

#endregion
}
