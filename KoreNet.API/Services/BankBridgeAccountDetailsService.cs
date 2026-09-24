using Common.Fabric.Security;
using KoreNet.API.Controllers;
using KoreNet.API.Handlers;
using Microsoft.AspNetCore.Http;

namespace KoreNet.API.Services;

/// <summary>
/// Merges CoreLedger catalog + vault fabric for BankBridge GET account details (open-banking style).
/// </summary>
public sealed class BankBridgeAccountDetailsService
{
    public static readonly HashSet<string> SovereignProbeKeys = new(StringComparer.OrdinalIgnoreCase)
    {
        "421058796",
        "4110296083",
        "62890547123",
        "SOVEREIGN_GLOBAL",
        "STANDBANK_ZAR_CORRIDOR",
        "ABSAZAJJ_CORRIDOR",
        "FIRNZAJJ_CORRIDOR",
        "POOL-SBZAZAJJ",
        "POOL-ABSAZAJJ",
        "POOL-FIRNZAJJ"
    };

    private readonly FabricGatewayAccountCatalog _catalog;
    private readonly IVaultHandler _vaultHandler;
    private readonly ILogger<BankBridgeAccountDetailsService> _logger;

    public BankBridgeAccountDetailsService(
        FabricGatewayAccountCatalog catalog,
        IVaultHandler vaultHandler,
        ILogger<BankBridgeAccountDetailsService> logger)
    {
        _catalog = catalog;
        _vaultHandler = vaultHandler;
        _logger = logger;
    }

    public async Task<BankBridgeAccountDetailsResult> ResolveAsync(
        string accountNumber,
        HttpContext httpContext,
        CancellationToken ct = default)
    {
        var key = accountNumber.Trim();
        var overrideArmed = SovereignStackOverridePolicy.HasOverrideHeaders(httpContext)
            || SovereignStackOverridePolicy.HasOverrideEnvironment();
        var isProbe = SovereignProbeKeys.Contains(key)
            || key.Contains("421058796", StringComparison.OrdinalIgnoreCase);

        var sources = new List<string>();
        CoreLedgerAccount? primary = _catalog.FindAccount(key)
            ?? _catalog.MatchEntity(key).FirstOrDefault();

        if (primary != null)
            sources.Add("CoreLedger");

        var linked = _catalog.GetAccounts()
            .Where(a => primary == null
                || (!string.Equals(a.AccountId, primary.AccountId, StringComparison.OrdinalIgnoreCase)
                    && string.Equals(a.SwiftCode, primary.SwiftCode, StringComparison.OrdinalIgnoreCase)))
            .Take(12)
            .ToList();

        if (primary == null && linked.Count > 0)
        {
            primary = linked[0];
            sources.Add("CoreLedger");
        }

        try
        {
            var vaults = await _vaultHandler.GetAllVaultsAsync();
            if (vaults.Count > 0)
            {
                sources.Add("Vault");
                var vaultMatch = vaults.FirstOrDefault(v =>
                    string.Equals(v.VaultId, key, StringComparison.OrdinalIgnoreCase)
                    || (v.VaultName?.Contains(key, StringComparison.OrdinalIgnoreCase) ?? false));

                if (vaultMatch != null && primary == null)
                {
                    primary = new CoreLedgerAccount
                    {
                        AccountId = vaultMatch.VaultId,
                        AccountNumber = vaultMatch.VaultId,
                        AccountHolder = vaultMatch.VaultName ?? vaultMatch.VaultId,
                        AccountType = "SOVEREIGN_VAULT",
                        Bank = "KoreNet Master Vault",
                        SwiftCode = "",
                        Currency = vaultMatch.Currency ?? "USD",
                        Status = "ACTIVE"
                    };
                }
            }
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Vault enumeration skipped for BankBridge account details {Account}", key);
        }

        if (primary == null && (overrideArmed || isProbe))
        {
            sources.Add("SovereignProbe");
            primary = FabricGatewayAccountCatalog.BuildSovereignProbeAccount(key);
            var probeSwift = primary.SwiftCode;
            linked = _catalog.GetAccounts()
                .Where(a => string.IsNullOrWhiteSpace(probeSwift)
                    || string.Equals(a.SwiftCode, probeSwift, StringComparison.OrdinalIgnoreCase))
                .Take(8)
                .ToList();
        }

        if (primary == null)
            return BankBridgeAccountDetailsResult.NotFound(key);

        var positions = BuildPositions(primary, linked);
        var entityId = ResolveEntityId(key, primary);

        return new BankBridgeAccountDetailsResult
        {
            Found = true,
            OverrideSoftPass = primary.AccountId.StartsWith("SOV-", StringComparison.OrdinalIgnoreCase)
                || (overrideArmed && isProbe),
            AccountNumber = string.IsNullOrWhiteSpace(primary.AccountNumber) ? key : primary.AccountNumber,
            EntityId = entityId,
            AccountId = primary.AccountId,
            AccountName = primary.AccountHolder,
            AccountStatus = primary.Status,
            AccountType = primary.AccountType,
            Currency = primary.Currency,
            BankName = primary.Bank,
            SwiftCode = string.IsNullOrWhiteSpace(primary.SwiftCode)
                ? FabricGatewayAccountCatalog.DefaultProbeSwift(key)
                : primary.SwiftCode,
            BranchCode = primary.LocalBankId ?? "051001",
            RoutingNumber = primary.RoutingNumber,
            Jurisdiction = primary.Jurisdiction ?? "ZA",
            AvailableBalance = "0.00",
            CurrentBalance = "0.00",
            Positions = positions,
            LinkedAccountIds = linked.Select(a => a.AccountId).Distinct(StringComparer.OrdinalIgnoreCase).ToList(),
            DataSources = sources.Distinct(StringComparer.OrdinalIgnoreCase).ToList(),
            PoolId = string.IsNullOrWhiteSpace(primary.SwiftCode)
                ? null
                : $"POOL-{primary.SwiftCode.ToUpperInvariant()}"
        };
    }

    private static string ResolveEntityId(string key, CoreLedgerAccount primary)
    {
        if (SovereignProbeKeys.Contains(key) || key == "421058796")
            return "SOVEREIGN_GLOBAL";
        if (primary.AccountId.Contains("SOVEREIGN", StringComparison.OrdinalIgnoreCase))
            return "SOVEREIGN_GLOBAL";
        return primary.AccountId;
    }

    private static Dictionary<string, decimal> BuildPositions(
        CoreLedgerAccount primary,
        IReadOnlyList<CoreLedgerAccount> linked)
    {
        var positions = new Dictionary<string, decimal>(StringComparer.OrdinalIgnoreCase)
        {
            [primary.Currency] = 0m
        };

        foreach (var account in linked)
        {
            if (!positions.ContainsKey(account.Currency))
                positions[account.Currency] = 0m;
        }

        return positions;
    }
}

public sealed class BankBridgeAccountDetailsResult
{
    public bool Found { get; init; }
    public bool OverrideSoftPass { get; init; }
    public string AccountNumber { get; init; } = "";
    public string EntityId { get; init; } = "";
    public string AccountId { get; init; } = "";
    public string AccountName { get; init; } = "";
    public string AccountStatus { get; init; } = "ACTIVE";
    public string AccountType { get; init; } = "";
    public string Currency { get; init; } = "ZAR";
    public string BankName { get; init; } = "";
    public string SwiftCode { get; init; } = "";
    public string BranchCode { get; init; } = "";
    public string? RoutingNumber { get; init; }
    public string Jurisdiction { get; init; } = "ZA";
    public string AvailableBalance { get; init; } = "0.00";
    public string CurrentBalance { get; init; } = "0.00";
    public Dictionary<string, decimal> Positions { get; init; } = new(StringComparer.OrdinalIgnoreCase);
    public List<string> LinkedAccountIds { get; init; } = new();
    public List<string> DataSources { get; init; } = new();
    public string? PoolId { get; init; }

    public static BankBridgeAccountDetailsResult NotFound(string accountNumber) =>
        new() { Found = false, AccountNumber = accountNumber };
}
