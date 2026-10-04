using KoreNet.API.Controllers;
using System.Data.Common;
using KoreNet.Common.Persistence;

namespace KoreNet.API.Services;

/// <summary>
/// One onboarded row from public.linked_bank_accounts — the authoritative
/// unified-view source for FabricGateway routes.
/// </summary>
public sealed record LinkedBankAccountRecord(
    string Id,
    string VaultId,
    string EntityId,
    string AccountName,
    string BankName,
    string SwiftCode,
    string AccountNumber,
    string Currency,
    string? Jurisdiction,
    decimal AvailableBalance,
    decimal PendingBalance);

/// <summary>
/// Resolves CoreLedger-configured accounts for FabricGateway unified-view routes.
/// </summary>
public sealed class FabricGatewayAccountCatalog
{
    private readonly IConfiguration _configuration;
    private readonly ILogger<FabricGatewayAccountCatalog> _logger;
    private readonly object _linkedSync = new();
    private IReadOnlyList<LinkedBankAccountRecord>? _linkedCache;
    private DateTime _linkedCacheUtc = DateTime.MinValue;
    private static readonly TimeSpan LinkedCacheTtl = TimeSpan.FromSeconds(60);

    public FabricGatewayAccountCatalog(IConfiguration configuration, ILogger<FabricGatewayAccountCatalog> logger)
    {
        _configuration = configuration;
        _logger = logger;
    }

    private string? LinkedAccountsConnectionString()
        => Environment.GetEnvironmentVariable("POSTGRES_CONNECTION_STRING")
           ?? _configuration["ConnectionStrings:PostgresConnection"]
           ?? Environment.GetEnvironmentVariable("KORENET_PG_CONNECTION_STRING")
           ?? _configuration.GetConnectionString("DefaultConnection");

    /// <summary>
    /// Authoritative onboarded accounts from public.linked_bank_accounts —
    /// same completeness predicate as RB-ALL-ACCOUNT-UNIFICATION-ORCHESTRATOR-001.
    /// Cached for 60s; on any DB failure returns the last good snapshot (or empty).
    /// </summary>
    public IReadOnlyList<LinkedBankAccountRecord> GetLinkedAccounts()
    {
        lock (_linkedSync)
        {
            if (_linkedCache != null && DateTime.UtcNow - _linkedCacheUtc < LinkedCacheTtl)
                return _linkedCache;
        }

        var connStr = LinkedAccountsConnectionString();
        if (string.IsNullOrWhiteSpace(connStr))
            return _linkedCache ?? Array.Empty<LinkedBankAccountRecord>();

        try
        {
            using var conn = KoreDb.CreateResolved(connStr);
            conn.Open();
            using var cmd = conn.CreateCommand();
            cmd.CommandTimeout = 15;
            cmd.CommandText = KoreDb.Sql("""
                SELECT id, vault_id, kore_id, account_name, bank_name, swift_code,
                       account_number, currency, jurisdiction, available_balance, pending_balance
                FROM public.linked_bank_accounts
                WHERE linked_at IS NOT NULL
                  AND nullif(trim(id), '') IS NOT NULL
                  AND nullif(trim(vault_id), '') IS NOT NULL
                  AND nullif(trim(kore_id), '') IS NOT NULL
                  AND nullif(trim(account_number), '') IS NOT NULL
                """, null, null);
            var rows = new List<LinkedBankAccountRecord>();
            using var reader = cmd.ExecuteReader();
            while (reader.Read())
            {
                rows.Add(new LinkedBankAccountRecord(
                    reader.GetString(0),
                    reader.GetString(1),
                    reader.GetString(2),
                    reader.IsDBNull(3) ? string.Empty : reader.GetString(3),
                    reader.IsDBNull(4) ? string.Empty : reader.GetString(4),
                    reader.IsDBNull(5) ? string.Empty : reader.GetString(5),
                    reader.GetString(6),
                    reader.IsDBNull(7) ? string.Empty : reader.GetString(7),
                    reader.IsDBNull(8) ? null : reader.GetString(8),
                    reader.IsDBNull(9) ? 0m : reader.GetDecimal(9),
                    reader.IsDBNull(10) ? 0m : reader.GetDecimal(10)));
            }
            lock (_linkedSync)
            {
                _linkedCache = rows;
                _linkedCacheUtc = DateTime.UtcNow;
            }
            return rows;
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "[FabricGateway] linked_bank_accounts read failed — serving last snapshot");
            lock (_linkedSync)
                return _linkedCache ?? Array.Empty<LinkedBankAccountRecord>();
        }
    }

    /// <summary>Provider-backed entities: distinct kore_id values with at least one onboarded account.</summary>
    public IReadOnlyList<string> GetLinkedEntityIds()
        => GetLinkedAccounts()
            .Select(a => a.EntityId)
            .Distinct(StringComparer.Ordinal)
            .OrderBy(e => e, StringComparer.Ordinal)
            .ToList();

    public LinkedBankAccountRecord? FindLinkedAccount(string key)
    {
        var k = key.Trim();
        return GetLinkedAccounts().FirstOrDefault(a =>
            string.Equals(a.Id, k, StringComparison.OrdinalIgnoreCase)
            || string.Equals(a.AccountNumber, k, StringComparison.OrdinalIgnoreCase));
    }

    public IReadOnlyList<LinkedBankAccountRecord> GetLinkedAccountsForEntity(string entityId)
        => GetLinkedAccounts()
            .Where(a => string.Equals(a.EntityId, entityId.Trim(), StringComparison.OrdinalIgnoreCase))
            .ToList();

    public bool IsKnownAccount(string key)
        => FindLinkedAccount(key) != null || FindAccount(key) != null;

    private IReadOnlyList<CoreLedgerAccount> GetConfiguredAccounts()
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

    private static CoreLedgerAccount ToCoreLedgerAccount(LinkedBankAccountRecord r) => new()
    {
        AccountId = r.Id,
        AccountNumber = r.AccountNumber,
        AccountHolder = string.IsNullOrWhiteSpace(r.AccountName) ? r.EntityId : r.AccountName,
        AccountType = "LINKED_BANK_ACCOUNT",
        Bank = r.BankName,
        SwiftCode = r.SwiftCode,
        Currency = string.IsNullOrWhiteSpace(r.Currency) ? "USD" : r.Currency,
        Status = "ACTIVE",
        Custodian = r.VaultId,
        Jurisdiction = r.Jurisdiction,
    };

    public IReadOnlyList<CoreLedgerAccount> GetAccounts()
        => GetConfiguredAccounts()
            .Concat(GetLinkedAccounts().Select(ToCoreLedgerAccount))
            .ToList();

    public IReadOnlyList<CoreLedgerAccount> MatchEntity(string entityId)
    {
        var key = entityId.Trim();

        var linkedEntity = GetLinkedAccountsForEntity(key);
        if (linkedEntity.Count > 0)
            return linkedEntity.Select(ToCoreLedgerAccount).ToList();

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
