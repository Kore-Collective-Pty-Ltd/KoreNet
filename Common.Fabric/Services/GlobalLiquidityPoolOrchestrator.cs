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
    private const int PARALLEL_CONCURRENCY = 20;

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
        { "korenet-treasury", "http://korenet-treasury.default.svc.cluster.local" },
        { "korenet-treasury-module", "http://korenet-treasury-module.default.svc.cluster.local" },
        { "korenet-korevault-master", "http://korenet-korevault-master.default.svc.cluster.local" },
        { "korenet-korevault-ledger", "http://korenet-korevault-ledger.default.svc.cluster.local" },
        { "korenet-koresettlement", "http://korenet-koresettlement.default.svc.cluster.local" }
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

    public GlobalLiquidityPoolOrchestrator(ILogger<GlobalLiquidityPoolOrchestrator> logger, IHttpClientFactory httpClientFactory)
    {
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
}

#endregion
