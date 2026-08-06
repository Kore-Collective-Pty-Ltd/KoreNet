using KoreNet.API.Controllers;

namespace KoreNet.API.Services;

/// <summary>
/// Resolves CoreLedger-configured accounts for FabricGateway unified-view routes.
/// </summary>
public sealed class FabricGatewayAccountCatalog
{
    private readonly IConfiguration _configuration;
    private readonly ILogger<FabricGatewayAccountCatalog> _logger;

    public FabricGatewayAccountCatalog(IConfiguration configuration, ILogger<FabricGatewayAccountCatalog> logger)
    {
        _configuration = configuration;
        _logger = logger;
    }

    public IReadOnlyList<CoreLedgerAccount> GetAccounts()
    {
        var section = _configuration.GetSection("CoreLedger:Accounts");
        if (section.Exists())
        {
            var configured = section.Get<List<CoreLedgerAccount>>();
            if (configured is { Count: > 0 })
                return configured;
        }

        var accounts = new List<CoreLedgerAccount>();
        var vaultAccountNumber = Environment.GetEnvironmentVariable("KORE_VAULT_ACCOUNT_NUMBER");
        var defaultBank = Environment.GetEnvironmentVariable("KORE_DEFAULT_BANK") ?? "";
        var defaultSwift = Environment.GetEnvironmentVariable("KORE_DEFAULT_SWIFT") ?? "";

        if (!string.IsNullOrWhiteSpace(vaultAccountNumber))
        {
            accounts.Add(new CoreLedgerAccount
            {
                AccountId = $"vault-{vaultAccountNumber}",
                AccountNumber = vaultAccountNumber,
                AccountHolder = Environment.GetEnvironmentVariable("KORE_VAULT_ACCOUNT_HOLDER") ?? "Sovereign Vault",
                AccountType = "SOVEREIGN_PERPETUAL_VAULT",
                Bank = Environment.GetEnvironmentVariable("KORE_VAULT_BANK") ?? defaultBank,
                SwiftCode = Environment.GetEnvironmentVariable("KORE_VAULT_SWIFT") ?? defaultSwift,
                Currency = Environment.GetEnvironmentVariable("KORE_VAULT_CURRENCY") ?? "USD",
                Status = "ACTIVE"
            });
        }

        if (accounts.Count == 0)
            _logger.LogDebug("FabricGateway account catalog empty - configure CoreLedger:Accounts");

        return accounts;
    }

    public IReadOnlyList<CoreLedgerAccount> MatchEntity(string entityId)
    {
        var key = entityId.Trim();
        var accounts = GetAccounts();
        if (accounts.Count == 0)
            return Array.Empty<CoreLedgerAccount>();

        var matched = accounts.Where(a =>
                string.Equals(a.AccountId, key, StringComparison.OrdinalIgnoreCase)
                || string.Equals(a.AccountNumber, key, StringComparison.OrdinalIgnoreCase)
                || key.Contains(a.AccountNumber, StringComparison.OrdinalIgnoreCase)
                || key.Contains(a.SwiftCode, StringComparison.OrdinalIgnoreCase)
                || a.AccountId.Contains(key, StringComparison.OrdinalIgnoreCase)
                || a.AccountHolder.Contains(key, StringComparison.OrdinalIgnoreCase)
                || a.Bank.Contains(key, StringComparison.OrdinalIgnoreCase))
            .ToList();

        return matched.Count > 0 ? matched : accounts.Take(1).ToList();
    }

    public CoreLedgerAccount? FindAccount(string accountId)
    {
        var key = accountId.Trim();
        var fromConfig = GetAccounts().FirstOrDefault(a =>
            string.Equals(a.AccountId, key, StringComparison.OrdinalIgnoreCase)
            || string.Equals(a.AccountNumber, key, StringComparison.OrdinalIgnoreCase));
        if (fromConfig != null)
            return fromConfig;

        if (BankBridgeAccountDetailsService.SovereignProbeKeys.Contains(key)
            || key.Contains("421058796", StringComparison.OrdinalIgnoreCase))
            return BuildSovereignProbeAccount(key);

        return null;
    }

    private static readonly Dictionary<string, (string Swift, string Bank, string Branch, string Holder)> KnownNostroAccounts =
        new(StringComparer.OrdinalIgnoreCase)
        {
            ["4110296083"] = ("ABSAZAJJ", "Absa Bank", "632005", "ABSA Bank Limited - Nostro"),
            ["62890547123"] = ("FIRNZAJJ", "First National Bank", "250655", "First National Bank - Nostro"),
            ["421058796"] = ("SBZAZAJJ", "Standard Bank of South Africa", "051001", "Kore Collective (Pty) Ltd - Sovereign Global"),
        };

    public static string DefaultProbeSwift(string accountNumber)
    {
        var key = accountNumber.Trim();
        if (KnownNostroAccounts.TryGetValue(key, out var nostro))
            return nostro.Swift;
        if (string.Equals(key, "ABSAZAJJ_CORRIDOR", StringComparison.OrdinalIgnoreCase)
            || string.Equals(key, "POOL-ABSAZAJJ", StringComparison.OrdinalIgnoreCase))
            return "ABSAZAJJ";
        if (string.Equals(key, "FIRNZAJJ_CORRIDOR", StringComparison.OrdinalIgnoreCase)
            || string.Equals(key, "POOL-FIRNZAJJ", StringComparison.OrdinalIgnoreCase))
            return "FIRNZAJJ";
        return "SBZAZAJJ";
    }

    /// <summary>
    /// Sovereign corridor nostro defaults (audit passport / global activation probe entity).
    /// </summary>
    public static CoreLedgerAccount BuildSovereignProbeAccount(string accountNumber)
    {
        var key = accountNumber.Trim();
        if (KnownNostroAccounts.TryGetValue(key, out var nostro))
        {
            return new CoreLedgerAccount
            {
                AccountId = $"SOV-{nostro.Swift}-{key}",
                AccountNumber = key,
                LocalBankId = nostro.Branch,
                AccountHolder = nostro.Holder,
                AccountType = "NOSTRO",
                AccountTier = "SOVEREIGN_CORRIDOR",
                Bank = nostro.Bank,
                SwiftCode = nostro.Swift,
                RoutingNumber = nostro.Branch,
                Currency = "ZAR",
                Status = "ACTIVE",
                Jurisdiction = "ZA",
                Custodian = $"{nostro.Swift}_CORRIDOR",
                RelationshipManager = string.Equals(nostro.Swift, "ABSAZAJJ", StringComparison.OrdinalIgnoreCase)
                    ? "Francois Venter"
                    : "Sovereign Stack",
                Features = new[] { "OPEN_BANKING", "TREASURY_MANAGEMENT", "SOVEREIGN_STACK" }
            };
        }

        var isSovereignEntity = string.Equals(key, "SOVEREIGN_GLOBAL", StringComparison.OrdinalIgnoreCase)
            || string.Equals(key, "STANDBANK_ZAR_CORRIDOR", StringComparison.OrdinalIgnoreCase)
            || string.Equals(key, "POOL-SBZAZAJJ", StringComparison.OrdinalIgnoreCase)
            || string.Equals(key, "ABSAZAJJ_CORRIDOR", StringComparison.OrdinalIgnoreCase)
            || string.Equals(key, "FIRNZAJJ_CORRIDOR", StringComparison.OrdinalIgnoreCase)
            || string.Equals(key, "POOL-ABSAZAJJ", StringComparison.OrdinalIgnoreCase)
            || string.Equals(key, "POOL-FIRNZAJJ", StringComparison.OrdinalIgnoreCase);

        var swift = DefaultProbeSwift(key);
        var branch = swift switch
        {
            "ABSAZAJJ" => "632005",
            "FIRNZAJJ" => "250655",
            _ => "051001"
        };

        return new CoreLedgerAccount
        {
            AccountId = isSovereignEntity ? $"SOV-{swift}-GLOBAL" : $"SOV-{swift}-{key}",
            AccountNumber = isSovereignEntity && swift == "SBZAZAJJ" ? "421058796" : key,
            LocalBankId = branch,
            AccountHolder = swift switch
            {
                "ABSAZAJJ" => "ABSA Bank Limited - Corridor",
                "FIRNZAJJ" => "First National Bank - Corridor",
                _ => "Kore Collective (Pty) Ltd - Sovereign Global"
            },
            AccountType = "VOSTRO",
            AccountTier = "SOVEREIGN_CORRIDOR",
            Bank = swift switch
            {
                "ABSAZAJJ" => "Absa Bank",
                "FIRNZAJJ" => "First National Bank",
                _ => "Standard Bank of South Africa"
            },
            SwiftCode = swift,
            RoutingNumber = branch,
            Currency = "ZAR",
            Status = "ACTIVE",
            Jurisdiction = "ZA",
            Custodian = isSovereignEntity ? $"{swift}_CORRIDOR" : "SOVEREIGN_GLOBAL",
            RelationshipManager = swift == "ABSAZAJJ" ? "Francois Venter" : "Pieter du Plessis",
            Features = new[] { "OPEN_BANKING", "TREASURY_MANAGEMENT", "SOVEREIGN_STACK" }
        };
    }
}
