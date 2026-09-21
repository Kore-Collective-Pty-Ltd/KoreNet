using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;
using Common.Fabric.ULL;

namespace Common.Fabric.Services.UnifiedAccount
{
    /// <summary>
    /// Unified Account Balance Service implementation.
    /// Aggregates KoreNet (SLT ledger), bank (Nostro), and treasury balances
    /// into a single queryable surface. Enables acting on any account from one place.
    /// </summary>
    public class UnifiedAccountBalanceService : IUnifiedAccountBalanceService
    {
        private readonly ILogger<UnifiedAccountBalanceService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly ILedgerService _ledgerService;
        private readonly IUniversalLiquidityLedgerService _ull;
        private readonly IKoreIdService _koreIdService;

        // In production this would be backed by FabricDbContext / INostroRepository.
        // Kept as an injected abstraction to avoid a direct EF dependency in Common.Fabric.
        private readonly ILinkedBankAccountStore _bankAccountStore;

        public UnifiedAccountBalanceService(
            ILogger<UnifiedAccountBalanceService> logger,
            IAuditTrail auditTrail,
            ILedgerService ledgerService,
            IUniversalLiquidityLedgerService ull,
            IKoreIdService koreIdService,
            ILinkedBankAccountStore bankAccountStore)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _ledgerService = ledgerService;
            _ull = ull;
            _koreIdService = koreIdService;
            _bankAccountStore = bankAccountStore;
        }

        public async Task<UnifiedAccountBalance> GetUnifiedBalanceAsync(
            string vaultId, string currency, CancellationToken ct = default)
        {
            _logger.LogInformation("UNIFIED_ACCOUNT: Getting balance for VaultId={VaultId}, Currency={Currency}",
                vaultId, currency);

            var result = new UnifiedAccountBalance
            {
                VaultId = vaultId,
                Currency = currency,
                AsOf = DateTime.UtcNow
            };

            // 1. KoreNet internal balance (SLT)
            try
            {
                var koreBalance = await _ledgerService.GetLedgerBalanceAsync(vaultId, currency, ct);
                result.KoreNetAvailableBalance = koreBalance.AvailableBalance;
                result.KoreNetPendingBalance   = koreBalance.PendingBalance;
                result.KoreNetFrozenBalance    = koreBalance.FrozenBalance;
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "UNIFIED_ACCOUNT: Could not fetch KoreNet balance for {VaultId}", vaultId);
            }

            // 2. Bank (Nostro) balance
            try
            {
                var linked = await _bankAccountStore.GetByVaultIdAsync(vaultId, ct);
                if (linked != null)
                {
                    result.BankAccountLinked    = true;
                    result.Currency             = linked.Currency;
                    result.BankName             = linked.BankName;
                    result.BankAccountNumber    = linked.AccountNumber;
                    result.BankSwiftCode        = linked.SwiftCode;
                    result.BankAvailableBalance = linked.AvailableBalance;
                    result.BankPendingBalance   = linked.PendingBalance;
                    result.Role                 = linked.Role;
                    result.AccountName          = linked.AccountName;
                    result.KoreId               = linked.KoreId;
                    result.IsReconciled         = linked.IsReconciled;
                }
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "UNIFIED_ACCOUNT: Could not fetch bank balance for {VaultId}", vaultId);
            }

            // 3. Treasury reserve (from ULL)
            try
            {
                var treasuryBalance = await _ull.GetAvailableBalanceAsync(vaultId, currency, ct);
                result.TreasuryReserveBalance = treasuryBalance;
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "UNIFIED_ACCOUNT: Could not fetch treasury reserve for {VaultId}", vaultId);
            }

            // §8 — a bank-confirmed figure may only exist where a bank account is linked.
            VaultSubledgerConstraints.AssertNoFabricatedBankBalance(
                result.BankAccountLinked, result.BankAvailableBalance);

            await _auditTrail.LogAsync("UnifiedBalanceQueried", new
            {
                vaultId,
                currency,
                vaultAttributedAvailable = result.KoreNetAvailableBalance,
                bankConfirmedAvailable   = result.BankAvailableBalance,
                treasuryReserve          = result.TreasuryReserveBalance,
                spendable                = result.SpendableBalance,
                bankLinked               = result.BankAccountLinked
            });

            return result;
        }

        public async Task<List<UnifiedAccountBalance>> GetAllLinkedAccountBalancesAsync(
            string koreId, CancellationToken ct = default)
        {
            _logger.LogInformation("UNIFIED_ACCOUNT: Getting all linked balances for KoreId={KoreId}", koreId);

            var linkedAccounts = await _bankAccountStore.GetAllByKoreIdAsync(koreId, ct);
            var balances = new List<UnifiedAccountBalance>();

            foreach (var account in linkedAccounts)
            {
                var balance = await GetUnifiedBalanceAsync(account.VaultId, account.Currency, ct);
                balances.Add(balance);
            }

            return balances;
        }

        public async Task<LinkBankAccountResult> LinkBankAccountAsync(
            LinkBankAccountRequest request, CancellationToken ct = default)
        {
            _logger.LogInformation(
                "UNIFIED_ACCOUNT: Linking bank account for VaultId={VaultId}, Bank={Bank}, Role={Role}",
                request.VaultId, request.BankName, request.Role);

            try
            {
                // Attribution must be traceable to an accountable identity — 'unknown' is refused.
                VaultSubledgerConstraints.AssertAccountableIdentity(
                    request.RequestedBy, nameof(request.RequestedBy));

                var existing = await _bankAccountStore.GetByVaultIdAsync(request.VaultId, ct);
                if (existing != null)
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
                        Error = sameLink ? null : "Vault is already linked to a different bank account."
                    };
                }

                var entry = new LinkedBankAccountEntry
                {
                    VaultId       = request.VaultId,
                    KoreId        = request.KoreId,
                    AccountName   = request.AccountName,
                    BankName      = request.BankName,
                    SwiftCode     = request.SwiftCode,
                    AccountNumber = request.AccountNumber,
                    Currency      = request.Currency,
                    Jurisdiction  = request.Jurisdiction,
                    Role          = request.Role,
                    LinkedAt      = DateTime.UtcNow,
                    LinkedBy      = request.RequestedBy
                };

                var id = await _bankAccountStore.CreateAsync(entry, ct);

                await _auditTrail.LogAsync("BankAccountLinked", new
                {
                    request.VaultId, request.KoreId, request.BankName,
                    request.AccountNumber, request.Role, linkedBy = request.RequestedBy
                });

                return new LinkBankAccountResult
                {
                    Success        = true,
                    VaultId        = request.VaultId,
                    NostroAccountId = id,
                    Role           = request.Role
                };
            }
            catch (VaultSubledgerViolationException ex)
            {
                _logger.LogWarning(
                    "UNIFIED_ACCOUNT: Bank link refused for {VaultId}: {Reason}",
                    request.VaultId, ex.Message);

                return new LinkBankAccountResult
                {
                    Success = false,
                    VaultId = request.VaultId,
                    Role    = request.Role,
                    Error   = ex.Message
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "UNIFIED_ACCOUNT: Failed to link bank account for {VaultId}", request.VaultId);
                throw;
            }
        }

        public async Task<UnifiedPaymentResult> InitiateUnifiedPaymentAsync(
            UnifiedPaymentRequest request, CancellationToken ct = default)
        {
            var paymentId = $"UPAY-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            _logger.LogInformation(
                "UNIFIED_ACCOUNT: Initiating unified payment {PaymentId}, Amount={Amount} {Currency}",
                paymentId, request.Amount, request.Currency);

            try
            {
                // Determine routing: if destination has a linked bank account, route via Nostro/SWIFT.
                // Otherwise route internally via SLT ledger posting.
                var destLink = await _bankAccountStore.GetByVaultIdAsync(request.DestinationVaultId, ct);
                string routedTo;

                if (destLink != null && !string.IsNullOrEmpty(destLink.SwiftCode))
                {
                    // Route to bank via ULL bank payment instruction
                    var bankPayRequest = new Services.BankPaymentInstructionRequest
                    {
                        DestinationAccount = destLink.AccountNumber,
                        Amount             = request.Amount,
                        Currency           = request.Currency,
                        BeneficiaryName    = destLink.AccountName,
                        PaymentType        = "RTGS",
                        ValueDate          = DateTime.UtcNow
                    };
                    await _ull.CreateBankPaymentInstructionAsync(bankPayRequest, ct);
                    routedTo = "Nostro/SWIFT";
                }
                else
                {
                    // Route internally via SLT ledger
                    var koreIdStr = request.KoreId ?? _koreIdService.GenerateKoreId(KoreIdType.Transaction);
                    var koreIdGuid = Guid.TryParse(koreIdStr, out var parsed) ? parsed : Guid.NewGuid();
                    var ledgerRequest = new LedgerEntryRequest
                    {
                        KoreId        = koreIdGuid,
                        VaultId       = request.SourceVaultId,
                        EntryType     = "TRANSFER",
                        Amount        = request.Amount,
                        Currency      = request.Currency,
                        Direction     = "DEBIT",
                        Reference     = request.DestinationVaultId,
                        Description   = request.Description,
                        ActorId       = request.RequestedBy,
                        CorrelationId = paymentId
                    };
                    await _ledgerService.CreateLedgerEntryAsync(ledgerRequest, ct);
                    routedTo = "SLT";
                }

                await _auditTrail.LogAsync("UnifiedPaymentInitiated", new
                {
                    paymentId,
                    request.SourceVaultId,
                    request.DestinationVaultId,
                    request.Amount,
                    request.Currency,
                    routedTo
                });

                return new UnifiedPaymentResult
                {
                    Success     = true,
                    PaymentId   = paymentId,
                    RoutedTo    = routedTo,
                    Amount      = request.Amount,
                    Currency    = request.Currency,
                    KoreId      = request.KoreId,
                    InitiatedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "UNIFIED_ACCOUNT: Payment {PaymentId} failed", paymentId);
                throw;
            }
        }

        public async Task<UnifiedAccountSummary> GetAccountSummaryAsync(
            string koreId, CancellationToken ct = default)
        {
            var accounts = await GetAllLinkedAccountBalancesAsync(koreId, ct);

            return new UnifiedAccountSummary
            {
                KoreId                = koreId,
                Accounts              = accounts,
                TotalKoreNetBalance   = accounts.Sum(a => a.KoreNetAvailableBalance),
                TotalBankBalance      = accounts.Sum(a => a.BankAvailableBalance),
                TotalTreasuryReserve  = accounts.Sum(a => a.TreasuryReserveBalance),
                Currency              = accounts.FirstOrDefault()?.Currency ?? "USD",
                AsOf                  = DateTime.UtcNow
            };
        }
    }

    // ---------------------------------------------------------------------------
    // Abstraction for linked bank account persistence (implemented in Fabric.Data)
    // ---------------------------------------------------------------------------

    public interface ILinkedBankAccountStore
    {
        Task<LinkedBankAccountEntry?> GetByVaultIdAsync(string vaultId, CancellationToken ct = default);
        Task<List<LinkedBankAccountEntry>> GetAllByKoreIdAsync(string koreId, CancellationToken ct = default);
        Task<string> CreateAsync(LinkedBankAccountEntry entry, CancellationToken ct = default);
        Task UpdateBalancesAsync(string vaultId, decimal availableBalance, decimal pendingBalance, bool isReconciled, CancellationToken ct = default);
    }

    public class LinkedBankAccountEntry
    {
        public string Id { get; set; } = string.Empty;
        public string VaultId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public AccountRole Role { get; set; }
        public string AccountName { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public string SwiftCode { get; set; } = string.Empty;
        public string AccountNumber { get; set; } = string.Empty;
        public string Currency { get; set; } = string.Empty;
        public string Jurisdiction { get; set; } = string.Empty;
        public decimal AvailableBalance { get; set; }
        public decimal PendingBalance { get; set; }
        public bool IsReconciled { get; set; }
        public DateTime LinkedAt { get; set; }
        public string LinkedBy { get; set; } = string.Empty;
    }

    // ---------------------------------------------------------------------------
    // Minimal DTO for bank payment routing from the unified layer.
    // Fields map to the ULL CreateBankPaymentInstructionAsync signature.
    // ---------------------------------------------------------------------------
    public class UnifiedBankPaymentRequest
    {
        public string SourceVaultId { get; set; } = string.Empty;
        public string DestinationAccount { get; set; } = string.Empty;
        public string DestinationSwift { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Reference { get; set; } = string.Empty;
        public string RequestedBy { get; set; } = string.Empty;
    }
}
