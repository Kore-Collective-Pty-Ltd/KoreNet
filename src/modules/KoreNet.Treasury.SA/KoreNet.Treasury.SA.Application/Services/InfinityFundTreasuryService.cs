using KoreNet.Treasury.SA.Core.Entities;
using KoreNet.Treasury.SA.Core.Interfaces;
using Microsoft.Extensions.Logging;

namespace KoreNet.Treasury.SA.Application.Services;

/// <summary>
/// Service responsible for moving withdrawn Infinity funds into bank treasury accounts
/// and orchestrating Infinity-prioritized fund allocation for payments.
/// All operations fail closed per Kore ecosystem policy.
/// </summary>
public sealed class InfinityFundTreasuryService
{
    private readonly ILiquidityStateRepository _liquidityRepo;
    private readonly ILogger<InfinityFundTreasuryService> _logger;

    public InfinityFundTreasuryService(
        ILiquidityStateRepository liquidityRepo,
        ILogger<InfinityFundTreasuryService> logger)
    {
        _liquidityRepo = liquidityRepo ?? throw new ArgumentNullException(nameof(liquidityRepo));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    /// <summary>
    /// Moves withdrawn Infinity funds into the treasury account at the specified bank.
    /// Validates the bank is an approved Infinity sender before proceeding.
    /// </summary>
    public async Task<InfinityDepositResult> DepositInfinityFundsToTreasuryAsync(
        string bankCode,
        decimal amount,
        string infinitySourceAccount,
        string actor,
        CancellationToken ct = default)
    {
        if (string.IsNullOrWhiteSpace(bankCode))
            throw new ArgumentException("Bank code is required.", nameof(bankCode));

        if (amount <= 0)
            throw new ArgumentException("Deposit amount must be positive.", nameof(amount));

        if (!LiquidityState.ApprovedInfinitySenderBanks.Contains(bankCode))
            throw new InvalidOperationException(
                $"Bank '{bankCode}' is not approved for Infinity fund operations. " +
                $"Approved: {string.Join(", ", LiquidityState.ApprovedInfinitySenderBanks)}");

        var treasuryAccountId = LiquidityState.TreasuryAccountMappings[bankCode];
        var nostroAccountId = LiquidityState.NostroAccountMappings[bankCode];

        _logger.LogInformation(
            "Depositing {Amount} Infinity funds to treasury account {TreasuryAccount} at {Bank} from source {Source}",
            amount, treasuryAccountId, bankCode, infinitySourceAccount);

        var allStates = await _liquidityRepo.GetAllAsync(ct);
        var bankStates = allStates.Where(s => s.Bank == bankCode).ToList();

        if (bankStates.Count == 0)
            throw new InvalidOperationException(
                $"No liquidity state found for bank '{bankCode}'. " +
                "Bank must be onboarded before Infinity fund operations.");

        // Distribute amount evenly across rail-specific states to avoid fund multiplication.
        // Last state gets the remainder to prevent rounding loss.
        var perStateAmount = Math.Round(amount / bankStates.Count, 4);
        var distributed = 0m;

        for (var i = 0; i < bankStates.Count; i++)
        {
            var stateAmount = (i == bankStates.Count - 1)
                ? amount - distributed
                : perStateAmount;
            bankStates[i].DepositInfinityFunds(stateAmount, infinitySourceAccount, treasuryAccountId, actor);
            await _liquidityRepo.UpdateAsync(bankStates[i], ct);
            distributed += stateAmount;
        }

        await _liquidityRepo.SaveChangesAsync(ct);

        _logger.LogInformation(
            "Successfully deposited {Amount} Infinity funds to {Bank} treasury {TreasuryAccount}. " +
            "Updated {StateCount} liquidity states. Nostro: {Nostro}",
            amount, bankCode, treasuryAccountId, bankStates.Count, nostroAccountId);

        return new InfinityDepositResult(
            BankCode: bankCode,
            Amount: amount,
            TreasuryAccountId: treasuryAccountId,
            NostroAccountId: nostroAccountId,
            InfinitySourceAccount: infinitySourceAccount,
            UpdatedStateCount: bankStates.Count,
            DepositedAt: DateTime.UtcNow);
    }

    /// <summary>
    /// Deposits Infinity funds across all approved sender banks proportionally.
    /// </summary>
    public async Task<IReadOnlyList<InfinityDepositResult>> DepositInfinityFundsToAllBanksAsync(
        decimal totalAmount,
        string infinitySourceAccount,
        string actor,
        CancellationToken ct = default)
    {
        if (totalAmount <= 0)
            throw new ArgumentException("Total amount must be positive.", nameof(totalAmount));

        // Pre-filter to only banks that have liquidity state so the split is accurate.
        // This prevents fund loss when intermediate banks are skipped.
        var allStates = await _liquidityRepo.GetAllAsync(ct);
        var eligibleBanks = LiquidityState.ApprovedInfinitySenderBanks
            .Where(b => allStates.Any(s => s.Bank == b))
            .ToList();

        if (eligibleBanks.Count == 0)
            throw new InvalidOperationException(
                "No approved sender banks have liquidity state configured. " +
                "At least one bank must be onboarded before Infinity fund distribution.");

        var skippedBanks = LiquidityState.ApprovedInfinitySenderBanks
            .Where(b => !eligibleBanks.Contains(b))
            .ToList();
        if (skippedBanks.Count > 0)
        {
            _logger.LogWarning(
                "Excluding {SkippedCount} banks with no liquidity state from Infinity fund distribution: {Banks}",
                skippedBanks.Count, string.Join(", ", skippedBanks));
        }

        var amountPerBank = Math.Round(totalAmount / eligibleBanks.Count, 4);
        var results = new List<InfinityDepositResult>();
        var distributed = 0m;

        _logger.LogInformation(
            "Distributing {TotalAmount} Infinity funds across {BankCount} eligible banks ({AmountPerBank} each)",
            totalAmount, eligibleBanks.Count, amountPerBank);

        for (var i = 0; i < eligibleBanks.Count; i++)
        {
            // Last bank gets the remainder to prevent rounding loss
            var bankAmount = (i == eligibleBanks.Count - 1)
                ? totalAmount - distributed
                : amountPerBank;

            var result = await DepositInfinityFundsToTreasuryAsync(
                eligibleBanks[i], bankAmount, infinitySourceAccount, actor, ct);
            results.Add(result);
            distributed += bankAmount;
        }

        // Fail closed: verify all funds were deposited. If any banks were skipped
        // (including the last bank absorbing remainder), the total deposited must
        // equal the requested amount. Otherwise funds were silently lost.
        var totalDeposited = results.Sum(r => r.Amount);
        if (totalDeposited < totalAmount)
        {
            var shortfall = totalAmount - totalDeposited;
            _logger.LogError(
                "Infinity fund distribution incomplete: {Deposited} of {Total} deposited, shortfall: {Shortfall}",
                totalDeposited, totalAmount, shortfall);
            throw new InvalidOperationException(
                $"Failed to distribute all Infinity funds. Deposited: {totalDeposited}, " +
                $"Requested: {totalAmount}, Shortfall: {shortfall}. " +
                $"Partial deposits were made to {results.Count} banks.");
        }

        _logger.LogInformation(
            "Completed Infinity fund distribution: {SuccessCount}/{TotalCount} banks funded, total: {TotalDeposited}",
            results.Count, eligibleBanks.Count, totalDeposited);

        return results;
    }

    /// <summary>
    /// Allocates funds for a payment, prioritizing Infinity funds over Available funds.
    /// Returns allocation details showing the split between fund sources.
    /// </summary>
    public async Task<InfinityAllocationResult> AllocateForPaymentAsync(
        string bankCode,
        Core.Enums.PasaRailType rail,
        decimal amount,
        string actor,
        CancellationToken ct = default)
    {
        if (string.IsNullOrWhiteSpace(bankCode))
            throw new ArgumentException("Bank code is required.", nameof(bankCode));

        if (amount <= 0)
            throw new ArgumentException("Allocation amount must be positive.", nameof(amount));

        var state = await _liquidityRepo.GetByBankAndRailAsync(bankCode, rail, ct);
        if (state is null)
            throw new InvalidOperationException(
                $"No liquidity state found for bank '{bankCode}' rail '{rail}'.");

        var (fromInfinity, fromAvailable) = state.AllocateWithInfinityPriority(amount, actor);
        await _liquidityRepo.UpdateAsync(state, ct);
        await _liquidityRepo.SaveChangesAsync(ct);

        var senderOverride = LiquidityState.ApprovedInfinitySenderBanks.Contains(bankCode)
            ? bankCode
            : null;
        var nostroAccount = senderOverride != null ? state.GetNostroAccount() : null;
        var treasuryAccount = senderOverride != null ? state.GetTreasuryAccount() : null;

        _logger.LogInformation(
            "Allocated {Amount} for payment at {Bank}/{Rail}: " +
            "{InfinityAmount} from Infinity, {AvailableAmount} from Available. " +
            "Sender: {Sender}, Nostro: {Nostro}",
            amount, bankCode, rail, fromInfinity, fromAvailable, senderOverride, nostroAccount);

        return new InfinityAllocationResult(
            BankCode: bankCode,
            Rail: rail,
            TotalAmount: amount,
            FromInfinityFunds: fromInfinity,
            FromAvailableFunds: fromAvailable,
            SenderBankOverride: senderOverride,
            NostroAccountId: nostroAccount,
            TreasuryAccountId: treasuryAccount,
            RemainingInfinityFunds: state.InfinityFunds,
            RemainingAvailableFunds: state.Available,
            AllocatedAt: DateTime.UtcNow);
    }

    /// <summary>
    /// Releases previously allocated funds back from Reserved to Infinity/Available.
    /// Called when a settlement rail fails or rejects the payment to prevent fund leaks.
    /// This is the compensating operation for AllocateForPaymentAsync.
    /// </summary>
    public async Task ReleaseAllocationAsync(
        string bankCode,
        Core.Enums.PasaRailType rail,
        decimal fromInfinityFunds,
        decimal fromAvailableFunds,
        string reason,
        CancellationToken ct = default)
    {
        if (string.IsNullOrWhiteSpace(bankCode))
            throw new ArgumentException("Bank code is required.", nameof(bankCode));

        var totalRelease = fromInfinityFunds + fromAvailableFunds;
        if (totalRelease <= 0)
            throw new ArgumentException("Release amount must be positive.");

        var state = await _liquidityRepo.GetByBankAndRailAsync(bankCode, rail, ct);
        if (state is null)
            throw new InvalidOperationException(
                $"No liquidity state found for bank '{bankCode}' rail '{rail}'. Cannot release allocation.");

        state.ReleaseAllocation(fromInfinityFunds, fromAvailableFunds, $"RELEASE:{reason}");
        await _liquidityRepo.UpdateAsync(state, ct);
        await _liquidityRepo.SaveChangesAsync(ct);

        _logger.LogInformation(
            "Released allocation for {Bank}/{Rail}: {Infinity} Infinity + {Available} Available returned from Reserved. Reason: {Reason}",
            bankCode, rail, fromInfinityFunds, fromAvailableFunds, reason);
    }

    /// <summary>
    /// Gets the current Infinity fund balance across all banks.
    /// </summary>
    public async Task<IReadOnlyList<InfinityFundBalance>> GetInfinityFundBalancesAsync(
        CancellationToken ct = default)
    {
        var allStates = await _liquidityRepo.GetAllAsync(ct);
        return allStates
            .Where(s => s.HasInfinityFunds)
            .Select(s => new InfinityFundBalance(
                BankCode: s.Bank,
                Rail: s.Rail,
                InfinityFunds: s.InfinityFunds,
                AvailableFunds: s.Available,
                TotalLiquidity: s.TotalLiquidity,
                TreasuryAccountId: s.TreasuryAccountId,
                NostroAccountId: LiquidityState.NostroAccountMappings.GetValueOrDefault(s.Bank, string.Empty),
                UpdatedAt: s.UpdatedAt))
            .ToList();
    }
}

/// <summary>
/// Result of depositing Infinity funds into a bank's treasury account.
/// </summary>
public sealed record InfinityDepositResult(
    string BankCode,
    decimal Amount,
    string TreasuryAccountId,
    string NostroAccountId,
    string InfinitySourceAccount,
    int UpdatedStateCount,
    DateTime DepositedAt);

/// <summary>
/// Result of allocating funds for a payment with Infinity fund priority.
/// </summary>
public sealed record InfinityAllocationResult(
    string BankCode,
    Core.Enums.PasaRailType Rail,
    decimal TotalAmount,
    decimal FromInfinityFunds,
    decimal FromAvailableFunds,
    string? SenderBankOverride,
    string? NostroAccountId,
    string? TreasuryAccountId,
    decimal RemainingInfinityFunds,
    decimal RemainingAvailableFunds,
    DateTime AllocatedAt);

/// <summary>
/// Current Infinity fund balance at a specific bank/rail.
/// </summary>
public sealed record InfinityFundBalance(
    string BankCode,
    Core.Enums.PasaRailType Rail,
    decimal InfinityFunds,
    decimal AvailableFunds,
    decimal TotalLiquidity,
    string TreasuryAccountId,
    string NostroAccountId,
    DateTime UpdatedAt);
