using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Services.UnifiedAccount;

namespace KoreNet.API.Services.UnifiedAccount;

/// <summary>
/// Lightweight unified-account adapter for Unify/sovereign endpoints when full ledger mesh is unavailable.
/// </summary>
public sealed class MinimalUnifiedAccountBalanceService : IUnifiedAccountBalanceService
{
    private readonly ILinkedBankAccountStore _bankAccountStore;

    public MinimalUnifiedAccountBalanceService(ILinkedBankAccountStore bankAccountStore)
    {
        _bankAccountStore = bankAccountStore;
    }

    public async Task<UnifiedAccountBalance> GetUnifiedBalanceAsync(string vaultId, string currency, CancellationToken ct = default)
    {
        var linked = await _bankAccountStore.GetByVaultIdAsync(vaultId, ct);
        return new UnifiedAccountBalance
        {
            VaultId = vaultId,
            KoreId = linked?.KoreId ?? string.Empty,
            AccountName = linked?.AccountName ?? string.Empty,
            Role = linked?.Role ?? AccountRole.Internal,
            Currency = linked?.Currency ?? currency,
            KoreNetAvailableBalance = 0m,
            BankAvailableBalance = linked?.AvailableBalance ?? 0m,
            BankPendingBalance = linked?.PendingBalance ?? 0m,
            BankName = linked?.BankName,
            BankAccountNumber = linked?.AccountNumber,
            BankSwiftCode = linked?.SwiftCode,
            BankAccountLinked = linked is not null,
            AsOf = DateTime.UtcNow,
            IsReconciled = linked?.IsReconciled ?? false,
        };
    }

    public async Task<List<UnifiedAccountBalance>> GetAllLinkedAccountBalancesAsync(string koreId, CancellationToken ct = default)
    {
        var linkedAccounts = await _bankAccountStore.GetAllByKoreIdAsync(koreId, ct);
        return linkedAccounts.Select(linked => new UnifiedAccountBalance
        {
            VaultId = linked.VaultId,
            KoreId = linked.KoreId,
            AccountName = linked.AccountName,
            Role = linked.Role,
            Currency = linked.Currency,
            BankAvailableBalance = linked.AvailableBalance,
            BankPendingBalance = linked.PendingBalance,
            BankName = linked.BankName,
            BankAccountNumber = linked.AccountNumber,
            BankSwiftCode = linked.SwiftCode,
            BankAccountLinked = true,
            AsOf = DateTime.UtcNow,
            IsReconciled = linked.IsReconciled,
        }).ToList();
    }

    public async Task<LinkBankAccountResult> LinkBankAccountAsync(LinkBankAccountRequest request, CancellationToken ct = default)
    {
        var existing = await _bankAccountStore.GetByVaultIdAsync(request.VaultId, ct);
        if (existing is not null)
        {
            var sameLink = string.Equals(existing.AccountNumber, request.AccountNumber, StringComparison.Ordinal)
                && string.Equals(existing.SwiftCode, request.SwiftCode, StringComparison.OrdinalIgnoreCase)
                && string.Equals(existing.KoreId, request.KoreId, StringComparison.OrdinalIgnoreCase);

            return new LinkBankAccountResult
            {
                Success = sameLink,
                VaultId = request.VaultId,
                NostroAccountId = existing.Id,
                Role = existing.Role,
                Error = sameLink ? null : "Vault is already linked to a different bank account.",
            };
        }

        var id = await _bankAccountStore.CreateAsync(new LinkedBankAccountEntry
        {
            VaultId = request.VaultId,
            KoreId = request.KoreId,
            Role = request.Role,
            AccountName = request.AccountName,
            BankName = request.BankName,
            SwiftCode = request.SwiftCode,
            AccountNumber = request.AccountNumber,
            Currency = request.Currency,
            Jurisdiction = request.Jurisdiction,
            LinkedAt = DateTime.UtcNow,
            LinkedBy = request.RequestedBy,
        }, ct);

        return new LinkBankAccountResult
        {
            Success = true,
            VaultId = request.VaultId,
            NostroAccountId = id,
            Role = request.Role,
        };
    }

    public Task<UnifiedPaymentResult> InitiateUnifiedPaymentAsync(UnifiedPaymentRequest request, CancellationToken ct = default) =>
        Task.FromResult(new UnifiedPaymentResult
        {
            Success = false,
            Error = "Unified payments require full ledger integration",
            Amount = request.Amount,
            Currency = request.Currency,
        });

    public async Task<UnifiedAccountSummary> GetAccountSummaryAsync(string koreId, CancellationToken ct = default)
    {
        var accounts = await GetAllLinkedAccountBalancesAsync(koreId, ct);
        return new UnifiedAccountSummary
        {
            KoreId = koreId,
            Accounts = accounts,
            TotalBankBalance = accounts.Sum(account => account.BankAvailableBalance),
            Currency = accounts.FirstOrDefault()?.Currency ?? string.Empty,
            AsOf = DateTime.UtcNow,
        };
    }
}
