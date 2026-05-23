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
            _logger.LogDebug("FabricGateway account catalog empty — configure CoreLedger:Accounts");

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
        return GetAccounts().FirstOrDefault(a =>
            string.Equals(a.AccountId, key, StringComparison.OrdinalIgnoreCase)
            || string.Equals(a.AccountNumber, key, StringComparison.OrdinalIgnoreCase));
    }
}
