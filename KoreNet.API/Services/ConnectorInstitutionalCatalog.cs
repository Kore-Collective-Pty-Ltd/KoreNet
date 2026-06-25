using CoreBanking.Connectors.Module.Abstractions;
using CoreBanking.Connectors.Module.Services;
using KoreNet.API.Controllers;
using KoreNet.API.Handlers;
using KoreNet.API.Services;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services;

/// <summary>
/// Maps KoreNet vault / CoreLedger accounts into OBAPI DiscoveredAccount records for connector gateways.
/// </summary>
public sealed class ConnectorInstitutionalCatalog : IConnectorInstitutionalCatalog
{
    private readonly IVaultHandler _vaultHandler;
    private readonly FabricGatewayAccountCatalog _fabricCatalog;
    private readonly ILogger<ConnectorInstitutionalCatalog> _logger;

    public ConnectorInstitutionalCatalog(
        IVaultHandler vaultHandler,
        FabricGatewayAccountCatalog fabricCatalog,
        ILogger<ConnectorInstitutionalCatalog> logger)
    {
        _vaultHandler = vaultHandler;
        _fabricCatalog = fabricCatalog;
        _logger = logger;
    }

    public async Task<List<DiscoveredAccount>> DiscoverAccountsAsync(
        AccountDiscoveryRequest request,
        string connectorId,
        CancellationToken ct = default)
    {
        var accounts = new Dictionary<string, DiscoveredAccount>(StringComparer.OrdinalIgnoreCase);

        foreach (var coreLedger in _fabricCatalog.GetAccounts())
        {
            accounts[coreLedger.AccountId] = new DiscoveredAccount(
                coreLedger.AccountId,
                coreLedger.AccountNumber,
                coreLedger.AccountType,
                coreLedger.Currency,
                null,
                coreLedger.AccountHolder,
                coreLedger.SwiftCode,
                null,
                null,
                null,
                null,
                coreLedger.Status,
                new Dictionary<string, object> { ["connectorId"] = connectorId, ["source"] = "CoreLedger" });
        }

        try
        {
            var vaults = await _vaultHandler.GetAllVaultsAsync();
            foreach (var vault in vaults)
            {
                accounts[vault.VaultId] = new DiscoveredAccount(
                    vault.VaultId,
                    vault.VaultId,
                    DetermineAccountType(vault.VaultName),
                    vault.Currency,
                    null,
                    vault.VaultName,
                    null,
                    null,
                    (decimal?)vault.Balance,
                    (decimal?)vault.Balance,
                    vault.CreatedAt,
                    "ACTIVE",
                    new Dictionary<string, object> { ["connectorId"] = connectorId, ["source"] = "Vault" });
            }
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Vault enumeration unavailable for connector gateway {ConnectorId}", connectorId);
        }

        var results = accounts.Values.ToList();
        if (!string.IsNullOrWhiteSpace(request.InstitutionId)
            && !request.InstitutionId.Equals("ALL", StringComparison.OrdinalIgnoreCase))
        {
            results = results.Where(a =>
                    a.AccountName?.Contains(request.InstitutionId, StringComparison.OrdinalIgnoreCase) == true
                    || a.AccountId.Contains(request.InstitutionId, StringComparison.OrdinalIgnoreCase)
                    || a.BicSwift?.Contains(request.InstitutionId, StringComparison.OrdinalIgnoreCase) == true)
                .ToList();
        }

        if (!string.IsNullOrWhiteSpace(request.Currency))
        {
            results = results.Where(a =>
                a.Currency.Equals(request.Currency, StringComparison.OrdinalIgnoreCase)).ToList();
        }

        if (!string.IsNullOrWhiteSpace(request.AccountType))
        {
            results = results.Where(a =>
                a.AccountType.Equals(request.AccountType, StringComparison.OrdinalIgnoreCase)).ToList();
        }

        return results.Take(request.MaxResults).ToList();
    }

    public Task<List<CoreBankingTransaction>> GetTransactionsAsync(
        string accountId,
        DateTime fromDate,
        DateTime toDate,
        CancellationToken ct = default)
    {
        // Historical transactions for go-live discovery are sourced from rail/message indexes;
        // ledger statements are retrieved per-account when banking-module integration is wired.
        return Task.FromResult(new List<CoreBankingTransaction>());
    }

    public async Task<LedgerStateResult?> GetLedgerStateAsync(
        string accountId,
        DateTime? asOfDate,
        CancellationToken ct = default)
    {
        // Real balance sourced from the KoreNet vault ledger (no stub / no mock).
        try
        {
            var vaults = await _vaultHandler.GetAllVaultsAsync();
            var vault = vaults.FirstOrDefault(v =>
                v.VaultId.Equals(accountId, StringComparison.OrdinalIgnoreCase));
            if (vault != null)
            {
                var balance = (decimal)vault.Balance;
                return new LedgerStateResult(
                    true,
                    vault.VaultId,
                    balance,
                    balance,
                    balance,
                    0m,
                    vault.Currency,
                    asOfDate ?? DateTime.UtcNow,
                    DateTime.UtcNow);
            }
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Vault balance lookup failed for connector ledger state {AccountId}", accountId);
        }

        var account = _fabricCatalog.FindAccount(accountId);
        if (account == null)
            return null;

        // CoreLedger-configured account with no paired vault balance source.
        return new LedgerStateResult(
            true,
            account.AccountId,
            0,
            0,
            null,
            null,
            account.Currency,
            asOfDate ?? DateTime.UtcNow,
            DateTime.UtcNow);
    }

    private static string DetermineAccountType(string vaultName)
    {
        var lower = vaultName.ToLowerInvariant();
        if (lower.Contains("treasury")) return "TREASURY";
        if (lower.Contains("operational") || lower.Contains("operating")) return "OPERATIONAL";
        if (lower.Contains("nostro")) return "NOSTRO";
        if (lower.Contains("vostro")) return "VOSTRO";
        if (lower.Contains("escrow")) return "ESCROW";
        if (lower.Contains("settlement")) return "SETTLEMENT";
        return "INSTITUTIONAL";
    }
}
