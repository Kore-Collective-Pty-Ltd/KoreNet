using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Services.UnifiedAccount;

namespace KoreNet.API.Services.UnifiedAccount;

/// <summary>
/// Lightweight unified-account adapter for Unify/sovereign endpoints when full ledger mesh is unavailable.
/// </summary>
public sealed class MinimalUnifiedAccountBalanceService : IUnifiedAccountBalanceService
{
    public Task<UnifiedAccountBalance> GetUnifiedBalanceAsync(string vaultId, string currency, CancellationToken ct = default) =>
        Task.FromResult(new UnifiedAccountBalance
        {
            VaultId = vaultId,
            Currency = currency,
            KoreNetAvailableBalance = 0m,
            BankAvailableBalance = 0m,
            AsOf = DateTime.UtcNow,
            IsReconciled = true,
        });

    public Task<List<UnifiedAccountBalance>> GetAllLinkedAccountBalancesAsync(string koreId, CancellationToken ct = default) =>
        Task.FromResult(new List<UnifiedAccountBalance>());

    public Task<LinkBankAccountResult> LinkBankAccountAsync(LinkBankAccountRequest request, CancellationToken ct = default) =>
        Task.FromResult(new LinkBankAccountResult
        {
            Success = true,
            VaultId = request.VaultId,
            NostroAccountId = request.AccountNumber,
            Role = request.Role,
        });

    public Task<UnifiedPaymentResult> InitiateUnifiedPaymentAsync(UnifiedPaymentRequest request, CancellationToken ct = default) =>
        Task.FromResult(new UnifiedPaymentResult
        {
            Success = false,
            Error = "Unified payments require full ledger integration",
            Amount = request.Amount,
            Currency = request.Currency,
        });

    public Task<UnifiedAccountSummary> GetAccountSummaryAsync(string koreId, CancellationToken ct = default) =>
        Task.FromResult(new UnifiedAccountSummary
        {
            KoreId = koreId,
            Accounts = new List<UnifiedAccountBalance>(),
            AsOf = DateTime.UtcNow,
        });
}
