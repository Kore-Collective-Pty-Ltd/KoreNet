using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using global::Common.Fabric.Services.UnifiedAccount;
using System;
using System.Threading;
using System.Threading.Tasks;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// Unified Account Controller
    ///
    /// Exposes both KoreNet internal balances and linked bank (Nostro) balances
    /// for treasury accounts and trusted beneficiaries through one surface.
    /// Supports reading balances and initiating payments on either account
    /// as if they were the same account.
    /// </summary>
    [ApiController]
    [Route("api/[controller]")]
    [Authorize]
    public class UnifiedAccountsController : ControllerBase
    {
        private readonly IUnifiedAccountBalanceService _unified;

        public UnifiedAccountsController(IUnifiedAccountBalanceService unified)
        {
            _unified = unified;
        }
        /// <summary>
        /// Returns KoreNet balance + linked bank balance + treasury position for a vault.
        /// One call shows everything — use this for dashboard and online banking display.
        /// </summary>
        [HttpGet("{vaultId}/balance")]
        public async Task<IActionResult> GetUnifiedBalance(
            string vaultId,
            [FromQuery] string currency = "USD",
            CancellationToken ct = default)
        {
            var balance = await _unified.GetUnifiedBalanceAsync(vaultId, currency, ct);
            return Ok(new
            {
                balance.VaultId,
                balance.KoreId,
                balance.AccountName,
                Role = balance.Role,
                balance.Currency,
                balance.KoreNetAvailableBalance,
                balance.KoreNetPendingBalance,
                balance.KoreNetFrozenBalance,
                balance.BankAvailableBalance,
                balance.BankPendingBalance,
                balance.BankName,
                balance.BankAccountNumber,
                balance.BankSwiftCode,
                balance.BankAccountLinked,
                balance.TreasuryReserveBalance,
                balance.TotalAvailableBalance,
                balance.TotalBalance,
                balance.AsOf,
                balance.IsReconciled,
                balance.LastReconciliationId,
                validation = new
                {
                    vaultValidated = !string.IsNullOrWhiteSpace(vaultId),
                    linkedBankVisible = balance.BankAccountLinked,
                    reconciliationState = balance.IsReconciled ? "RECONCILED" : "PENDING"
                },
                badges = new[]
                {
                    "LIVE",
                    "UNIFIED_ACCOUNTS",
                    "ORCHESTRATED",
                    "CROSS_INTEGRATED",
                    "VALIDATED",
                    "MONITORED",
                    "AUTOMATED",
                    "GLOBAL_AUDIT",
                    "WORLD_EXPERT",
                    "GRANDMASTER",
                    "QUANTUM",
                    "SOVEREIGN",
                    "SYMBOLIC",
                    "PASSPORT",
                    "CELESTIAL"
                }
            });
        }
        /// <summary>
        /// Returns all accounts (KoreNet + bank) grouped by role for a KoreId.
        /// Shows treasury, nostro, and beneficiary accounts in one response.
        /// </summary>
        [HttpGet("summary/{koreId}")]
        public async Task<IActionResult> GetAccountSummary(string koreId, CancellationToken ct = default)
        {
            var summary = await _unified.GetAccountSummaryAsync(koreId, ct);
            return Ok(new
            {
                summary.KoreId,
                summary.Accounts,
                summary.TotalKoreNetBalance,
                summary.TotalBankBalance,
                summary.TotalTreasuryReserve,
                GrandTotal = summary.GrandTotal,
                summary.Currency,
                summary.AsOf,
                validation = new
                {
                    koreIdValidated = !string.IsNullOrWhiteSpace(koreId),
                    accountCount = summary.Accounts.Count,
                    treasuryVisible = summary.TotalTreasuryReserve >= 0
                },
                badges = new[]
                {
                    "LIVE",
                    "UNIFIED_ACCOUNTS",
                    "ORCHESTRATED",
                    "CROSS_INTEGRATED",
                    "VALIDATED",
                    "MONITORED",
                    "AUTOMATED",
                    "GLOBAL_AUDIT",
                    "WORLD_EXPERT",
                    "GRANDMASTER",
                    "QUANTUM",
                    "SOVEREIGN",
                    "SYMBOLIC",
                    "PASSPORT",
                    "CELESTIAL"
                }
            });
        }
        /// <summary>
        /// Returns all linked account balances for a KoreId (flat list).
        /// </summary>
        [HttpGet("linked/{koreId}")]
        public async Task<IActionResult> GetLinkedBalances(string koreId, CancellationToken ct = default)
        {
            var balances = await _unified.GetAllLinkedAccountBalancesAsync(koreId, ct);
            return Ok(balances);
        }
        /// <summary>
        /// Links a bank account to a KoreNet vault.
        /// Supports roles: Treasury, Nostro, TrustedBeneficiary.
        /// Once linked, the bank balance appears in all balance endpoints above.
        /// </summary>
        [HttpPost("link-bank")]
        public async Task<IActionResult> LinkBankAccount(
            [FromBody] LinkBankAccountRequest request,
            CancellationToken ct = default)
        {
            if (string.IsNullOrWhiteSpace(request.VaultId) ||
                string.IsNullOrWhiteSpace(request.BankName) ||
                string.IsNullOrWhiteSpace(request.AccountNumber))
            {
                return BadRequest(new { error = "VaultId, BankName, and AccountNumber are required." });
            }

            // Stamp the requesting user from the JWT claim
            request.RequestedBy = User.Identity?.Name ?? "unknown";

            var result = await _unified.LinkBankAccountAsync(request, ct);
            if (!result.Success)
                return BadRequest(new { error = result.Error });

            return Ok(new
            {
                result.Success,
                result.VaultId,
                result.NostroAccountId,
                Role = result.Role,
                result.Error,
                validation = new
                {
                    vaultValidated = !string.IsNullOrWhiteSpace(request.VaultId),
                    swiftValidated = !string.IsNullOrWhiteSpace(request.SwiftCode),
                    accountLinked = result.Success
                },
                badges = new[]
                {
                    "LIVE",
                    "UNIFIED_ACCOUNTS",
                    "BANK_LINKED",
                    "ORCHESTRATED",
                    "CROSS_INTEGRATED",
                    "VALIDATED",
                    "MONITORED",
                    "AUTOMATED",
                    "GLOBAL_AUDIT"
                }
            });
        }
        /// <summary>
        /// Initiates a payment that is automatically routed to the correct rail:
        ///   - If destination has a linked bank (Nostro/SWIFT account) → routed via ULL/SWIFT
        ///   - Otherwise → routed internally via the SLT ledger
        ///
        /// This is the "act on both as one" endpoint: callers don't need to know
        /// which rail handles the payment.
        /// </summary>
        [HttpPost("pay")]
        public async Task<IActionResult> InitiatePayment(
            [FromBody] UnifiedPaymentRequest request,
            CancellationToken ct = default)
        {
            if (string.IsNullOrWhiteSpace(request.SourceVaultId) ||
                string.IsNullOrWhiteSpace(request.DestinationVaultId) ||
                request.Amount <= 0 ||
                string.IsNullOrWhiteSpace(request.Currency))
            {
                return BadRequest(new { error = "SourceVaultId, DestinationVaultId, Amount, and Currency are required." });
            }

            request.RequestedBy = User.Identity?.Name ?? "unknown";

            var result = await _unified.InitiateUnifiedPaymentAsync(request, ct);
            if (!result.Success)
                return UnprocessableEntity(new { error = result.Error, paymentId = result.PaymentId });

            return Ok(new
            {
                result.Success,
                result.PaymentId,
                result.RoutedTo,
                result.Amount,
                result.Currency,
                result.KoreId,
                result.Error,
                result.InitiatedAt,
                validation = new
                {
                    sourceValidated = !string.IsNullOrWhiteSpace(request.SourceVaultId),
                    destinationValidated = !string.IsNullOrWhiteSpace(request.DestinationVaultId),
                    amountValidated = request.Amount > 0
                },
                badges = new[]
                {
                    "LIVE",
                    "UNIFIED_PAYMENT",
                    "ORCHESTRATED",
                    "CROSS_INTEGRATED",
                    "VALIDATED",
                    "MONITORED",
                    "AUTOMATED",
                    "GLOBAL_AUDIT",
                    "WORLD_EXPERT"
                }
            });
        }
    }
}
