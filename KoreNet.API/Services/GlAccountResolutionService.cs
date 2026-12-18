using System;
using System.Collections.Generic;
using System.Linq;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Fabric.Data.Entities;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services
{
    /// <summary>
    /// Resolves the GL account used for settlement posting through the production
    /// fallback chain. Resolution is deliberately fail-soft: every tier is honest
    /// about what it queried, and failure of a lookup downgrades to the next tier
    /// rather than blocking money posting or hiding the original reference.
    /// </summary>
    public interface IGlAccountResolutionService
    {
        Task<GlAccountResolutionResult> ResolveAsync(
            GlAccountResolutionRequest request,
            CancellationToken ct = default);
    }

    public sealed record GlAccountCandidate(string Reference, string Source);

    public sealed record GlAccountResolutionRequest
    {
        public string PaymentReference { get; init; } = string.Empty;
        public string BankCode { get; init; } = string.Empty;
        public string Currency { get; init; } = string.Empty;

        /// <summary>Additional bank identifiers/names carried by the payment (SWIFT, canonical code, display name).</summary>
        public IReadOnlyList<string> BankAliases { get; init; } = Array.Empty<string>();

        /// <summary>Payment-specific GL account explicitly supplied with the payment.</summary>
        public string? RequestedAccountReference { get; init; }

        /// <summary>
        /// Canonical account references already resolved by the settlement flow
        /// (for example payment overrides and Infinity treasury/nostro allocation).
        /// </summary>
        public IReadOnlyList<GlAccountCandidate> CanonicalAccountCandidates { get; init; } =
            Array.Empty<GlAccountCandidate>();
    }

    public sealed record GlAccountResolutionResult
    {
        public string ResolvedAccountCode { get; init; } = string.Empty;
        public string ResolvedAccountName { get; init; } = string.Empty;
        public int TierNumber { get; init; }
        public string ResolutionTier { get; init; } = string.Empty;
        public string ResolutionSource { get; init; } = string.Empty;
        public string OriginalAccountReference { get; init; } = string.Empty;
        public string BankCode { get; init; } = string.Empty;
        public string Currency { get; init; } = string.Empty;
        public IReadOnlyList<string> Provenance { get; init; } = Array.Empty<string>();
    }

    public sealed class GlAccountResolutionService : IGlAccountResolutionService
    {
        /// <summary>
        /// Last-resort internal suspense account code. This is operational account
        /// data, not a secret; deployments can override it with the SUSPENSE row in
        /// gl_account_mappings or GLPosting:SuspenseAccount configuration.
        /// </summary>
        public const string DefaultSuspenseAccountCode = "GL-SUSPENSE-UNALLOCATED";
        public const string DefaultSuspenseAccountName = "GL suspense / unallocated settlement postings";

        private static readonly string[] NoiseTokens =
        {
            "BANK", "BANKING", "SA", "LTD", "LIMITED", "THE", "OPS", "BIZ", "BUSINESS",
            "CORP", "CORPORATE", "TREASURY"
        };

        private readonly FabricDbContext _context;
        private readonly IConfiguration _configuration;
        private readonly ILogger<GlAccountResolutionService> _logger;

        public GlAccountResolutionService(
            FabricDbContext context,
            IConfiguration configuration,
            ILogger<GlAccountResolutionService> logger)
        {
            _context = context;
            _configuration = configuration;
            _logger = logger;
        }

        public async Task<GlAccountResolutionResult> ResolveAsync(
            GlAccountResolutionRequest request,
            CancellationToken ct = default)
        {
            request ??= new GlAccountResolutionRequest();

            var currency = NormalizeCurrency(request.Currency);
            var bankCode = NormalizeWhitespace(request.BankCode);
            var bankCodes = BankIdentityValues(request.BankCode, request.BankAliases);
            var paymentReference = NormalizeWhitespace(request.PaymentReference);
            var originalReference = FirstNonBlank(
                request.RequestedAccountReference,
                paymentReference is not null && bankCode is not null
                    ? $"{paymentReference}|{bankCode}|{currency}"
                    : bankCode is not null ? $"{bankCode}|{currency}" : currency);
            var provenance = new List<string>();

            // ── Tier 1: exact payment-specific or bank+currency mapping ─────────
            var explicitReference = NormalizeWhitespace(request.RequestedAccountReference);
            if (explicitReference is not null)
            {
                provenance.Add("tier1: payment-supplied GL account reference accepted as the exact payment-specific mapping");
                return Result(explicitReference, "Payment-supplied GL account", 1, "TIER_1_EXACT",
                    "payment-request-gl-account", originalReference, bankCode, currency, provenance);
            }

            var exactMappings = await TryLoadExactMappingsAsync(paymentReference, bankCode, currency, provenance, ct);

            var paymentMapping = exactMappings
                .Where(m => m.MappingType == GlAccountMappingEntity.MappingTypePaymentExact)
                .Where(m => string.Equals(m.PaymentReference, paymentReference, StringComparison.OrdinalIgnoreCase))
                .OrderByDescending(m => m.Priority)
                .ThenByDescending(m => m.UpdatedAt)
                .FirstOrDefault();
            if (paymentMapping is not null)
            {
                provenance.Add($"tier1: exact payment mapping {paymentMapping.Id} matched payment reference");
                return MappingResult(paymentMapping, 1, "TIER_1_EXACT", originalReference, bankCode, currency, provenance);
            }

            foreach (var candidate in request.CanonicalAccountCandidates ?? Array.Empty<GlAccountCandidate>())
            {
                var reference = NormalizeWhitespace(candidate?.Reference);
                if (reference is null)
                    continue;

                var source = string.IsNullOrWhiteSpace(candidate?.Source)
                    ? "canonical-settlement-resolution"
                    : candidate!.Source;
                provenance.Add($"tier1: canonical settlement resolution supplied {reference} via {source}");
                return Result(reference, "Canonically resolved settlement account", 1, "TIER_1_EXACT",
                    source, originalReference, bankCode, currency, provenance);
            }

            var bankCurrencyMapping = exactMappings
                .Where(m => m.MappingType == GlAccountMappingEntity.MappingTypeBankCurrency)
                .Where(m => bankCodes.Any(b => string.Equals(NormalizeBank(b), NormalizeBank(m.BankCode), StringComparison.Ordinal)))
                .OrderByDescending(m => m.Priority)
                .ThenByDescending(m => m.UpdatedAt)
                .FirstOrDefault();
            if (bankCurrencyMapping is not null)
            {
                provenance.Add($"tier1: bank+currency mapping {bankCurrencyMapping.Id} matched bank and currency");
                return MappingResult(bankCurrencyMapping, 1, "TIER_1_EXACT", originalReference, bankCode, currency, provenance);
            }

            provenance.Add("tier1: no payment-specific, bank+currency, or canonical exact GL account resolved");

            // ── Tier 2: bank auto-resolution from registered bank account data ──
            var bankResolved = await TryResolveBankRegisteredAccountAsync(bankCodes, currency, provenance, ct);
            if (bankResolved is not null)
            {
                return Result(bankResolved.AccountCode, bankResolved.AccountName, 2, "TIER_2_BANK_AUTO_RESOLUTION",
                    bankResolved.Source, originalReference, bankCode, currency, provenance);
            }

            provenance.Add("tier2: no active registered bank nostro/paired/linked settlement account matched bank and currency");

            // ── Tier 3: currency-level default ─────────────────────────────────
            var currencyDefault = await TryResolveCurrencyDefaultAsync(currency, provenance, ct);
            if (currencyDefault is not null)
            {
                return Result(currencyDefault.AccountCode, currencyDefault.AccountName, 3, "TIER_3_CURRENCY_DEFAULT",
                    currencyDefault.Source, originalReference, bankCode, currency, provenance);
            }

            provenance.Add("tier3: no registered currency-level default GL settlement/clearing account matched");

            // ── Tier 4: suspense — never block, always provenance-marked ────────
            var suspense = await ResolveSuspenseAsync(currency, provenance, ct);
            provenance.Add("tier4: posting assigned to designated suspense/unallocated GL account; original reference retained for reconciliation");
            return Result(suspense.AccountCode, suspense.AccountName, 4, "TIER_4_SUSPENSE",
                suspense.Source, originalReference, bankCode, currency, provenance);
        }

        private async Task<List<GlAccountMappingEntity>> TryLoadExactMappingsAsync(
            string? paymentReference,
            string? bankCode,
            string currency,
            List<string> provenance,
            CancellationToken ct)
        {
            try
            {
                return await _context.GlAccountMappings
                    .AsNoTracking()
                    .Where(m => m.IsActive && m.Currency == currency &&
                        (m.MappingType == GlAccountMappingEntity.MappingTypePaymentExact ||
                         m.MappingType == GlAccountMappingEntity.MappingTypeBankCurrency))
                    .ToListAsync(ct);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex,
                    "GL exact mapping lookup unavailable for payment {PaymentReference}, bank {BankCode}, currency {Currency}; falling through tiers",
                    paymentReference, bankCode, currency);
                provenance.Add($"tier1: exact mapping lookup unavailable ({ex.GetType().Name}); fallback continued");
                return new List<GlAccountMappingEntity>();
            }
        }

        private async Task<BankRegisteredAccount?> TryResolveBankRegisteredAccountAsync(
            IReadOnlyList<string> bankCodes,
            string currency,
            List<string> provenance,
            CancellationToken ct)
        {
            if (bankCodes.Count == 0)
            {
                provenance.Add("tier2: bank code absent; bank auto-resolution cannot be attempted");
                return null;
            }

            var bankCode = string.Join("|", bankCodes);

            // Nostro registrations are the strongest bank-owned settlement account source.
            try
            {
                var nostroRows = await _context.NostroAccounts
                    .AsNoTracking()
                    .Where(n => n.IsActive && n.Currency == currency)
                    .ToListAsync(ct);

                var nostroMatches = nostroRows
                    .Where(n => bankCodes.Any(b => BankMatches(b, n.BankName) || BankMatches(b, n.SwiftCode)))
                    .ToList();

                var designatedNostro = nostroMatches
                    .Where(n => HasAnyRoleMarker(n.AccountRole, "settlement", "primary", "default") || n.EnableRealTimeSettlement)
                    .OrderByDescending(n => HasAnyRoleMarker(n.AccountRole, "settlement"))
                    .ThenByDescending(n => HasAnyRoleMarker(n.AccountRole, "primary", "default"))
                    .ThenByDescending(n => n.EnableRealTimeSettlement)
                    .ThenByDescending(n => n.IsReconciled)
                    .ThenByDescending(n => n.UpdatedAt)
                    .FirstOrDefault();

                // An unmarked account is safe to auto-select only when it is the
                // sole registered candidate; otherwise the account choice would be
                // arbitrary and tier 3/suspense is the honest fallback.
                var nostro = designatedNostro ?? (nostroMatches.Count == 1 ? nostroMatches[0] : null);

                if (nostro is not null)
                {
                    var selectionBasis = designatedNostro is not null
                        ? "designated settlement/primary/real-time registration"
                        : "sole registered bank/currency account";
                    provenance.Add($"tier2: active nostro_accounts row {nostro.NostroAccountId} auto-resolved for bank/currency using {selectionBasis}");
                    return new BankRegisteredAccount(
                        nostro.NostroAccountId,
                        $"{nostro.BankName} nostro settlement account {nostro.AccountNumber}",
                        $"nostro_accounts:{nostro.NostroAccountId}");
                }

                provenance.Add("tier2: nostro_accounts contained no active unambiguous bank/currency settlement match");
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex,
                    "Nostro bank auto-resolution lookup unavailable for bank {BankCode}, currency {Currency}; continuing fallback",
                    bankCode, currency);
                provenance.Add($"tier2: nostro lookup unavailable ({ex.GetType().Name}); fallback continued");
            }

            // Bank master/pairing rows are the next source. Their currency is carried
            // by the paired vault, so load the small pairing set and match in memory.
            try
            {
                var pairings = await _context.BankAccountPairings
                    .AsNoTracking()
                    .Where(p => p.IsActive)
                    .ToListAsync(ct);
                var vaultIds = pairings.Select(p => p.VaultId).Distinct(StringComparer.OrdinalIgnoreCase).ToList();
                var vaultCurrencies = await _context.Vaults
                    .AsNoTracking()
                    .Where(v => vaultIds.Contains(v.Id))
                    .Select(v => new { v.Id, v.Currency })
                    .ToListAsync(ct);
                var currencyByVault = vaultCurrencies.ToDictionary(v => v.Id, v => v.Currency, StringComparer.OrdinalIgnoreCase);

                var pairingMatches = pairings
                    .Where(p => bankCodes.Any(b => BankMatches(b, p.BankName) || BankMatches(b, p.SwiftCode)))
                    .Where(p => currencyByVault.TryGetValue(p.VaultId, out var vaultCurrency) &&
                        string.Equals(vaultCurrency, currency, StringComparison.OrdinalIgnoreCase))
                    .ToList();
                var nostroPairings = pairingMatches
                    .Where(p => p.IsNostroAccount)
                    .OrderByDescending(p => p.LedgerSyncEnabled)
                    .ThenByDescending(p => p.STPEnabled)
                    .ThenByDescending(p => p.LastModified)
                    .ToList();

                // Pairings do not carry a dedicated primary/default flag. Select a
                // nostro pairing only when it is unambiguous; otherwise select the
                // sole registered pairing. Ambiguity falls through rather than
                // guessing at a money account.
                var pairing = nostroPairings.Count == 1
                    ? nostroPairings[0]
                    : nostroPairings.Count == 0 && pairingMatches.Count == 1
                        ? pairingMatches[0]
                        : null;

                if (pairing is not null)
                {
                    var accountReference = FirstNonBlank(
                        pairing.NostroAccountReference,
                        pairing.IBAN,
                        pairing.AccountNumber,
                        pairing.Id);
                    var selectionBasis = pairing.IsNostroAccount
                        ? "unambiguous registered nostro pairing"
                        : "sole registered bank/currency pairing";
                    provenance.Add($"tier2: active bank_account_pairings row {pairing.Id} auto-resolved for bank/currency using {selectionBasis}");
                    return new BankRegisteredAccount(
                        accountReference!,
                        $"{pairing.BankName} registered settlement account",
                        $"bank_account_pairings:{pairing.Id}");
                }

                provenance.Add("tier2: bank_account_pairings contained no active unambiguous bank/currency settlement match");
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex,
                    "Bank pairing auto-resolution lookup unavailable for bank {BankCode}, currency {Currency}; continuing fallback",
                    bankCode, currency);
                provenance.Add($"tier2: bank pairing lookup unavailable ({ex.GetType().Name}); fallback continued");
            }

            // Linked bank accounts capture registered operating/treasury/nostro accounts
            // that are not represented in the two stronger sources above.
            try
            {
                var linkedRows = await _context.LinkedBankAccounts
                    .AsNoTracking()
                    .Where(a => a.Currency == currency)
                    .ToListAsync(ct);

                var linkedMatches = linkedRows
                    .Where(a => bankCodes.Any(b => BankMatches(b, a.BankName) || BankMatches(b, a.SwiftCode)))
                    .ToList();
                var designatedLinked = linkedMatches
                    .Where(a => HasAnyRoleMarker(a.Role, "settlement", "nostro", "primary", "default", "treasury"))
                    .OrderByDescending(a => HasAnyRoleMarker(a.Role, "settlement"))
                    .ThenByDescending(a => HasAnyRoleMarker(a.Role, "nostro"))
                    .ThenByDescending(a => HasAnyRoleMarker(a.Role, "primary", "default"))
                    .ThenByDescending(a => HasAnyRoleMarker(a.Role, "treasury"))
                    .ThenByDescending(a => a.IsReconciled)
                    .ThenByDescending(a => a.LinkedAt)
                    .FirstOrDefault();
                var linked = designatedLinked ?? (linkedMatches.Count == 1 ? linkedMatches[0] : null);

                if (linked is not null)
                {
                    var accountReference = FirstNonBlank(linked.AccountNumber, linked.Id);
                    var selectionBasis = designatedLinked is not null
                        ? "designated settlement/nostro/primary/treasury role"
                        : "sole registered bank/currency account";
                    provenance.Add($"tier2: linked_bank_accounts row {linked.Id} auto-resolved for bank/currency using {selectionBasis}");
                    return new BankRegisteredAccount(
                        accountReference!,
                        $"{linked.BankName} linked {linked.Role} account",
                        $"linked_bank_accounts:{linked.Id}");
                }

                provenance.Add("tier2: linked_bank_accounts contained no unambiguous bank/currency settlement match");
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex,
                    "Linked bank account auto-resolution lookup unavailable for bank {BankCode}, currency {Currency}; continuing fallback",
                    bankCode, currency);
                provenance.Add($"tier2: linked account lookup unavailable ({ex.GetType().Name}); fallback continued");
            }

            // CoreLedger account registrations are configuration-backed in this
            // deployment (the same source surfaced by CoreLedgerAccountsController).
            // They are deliberately the last tier-2 source: database bank/nostro
            // registrations are operational system-of-record data, while this is
            // deployment registration data.
            var configured = TryResolveConfiguredCoreLedgerAccount(bankCodes, currency, provenance);
            if (configured is not null)
                return configured;

            return null;
        }

        private BankRegisteredAccount? TryResolveConfiguredCoreLedgerAccount(
            IReadOnlyList<string> bankCodes,
            string currency,
            List<string> provenance)
        {
            try
            {
                var rows = _configuration.GetSection("CoreLedger:Accounts")
                    .GetChildren()
                    .Select((section, index) => new
                    {
                        Index = index,
                        AccountId = section["AccountId"],
                        AccountNumber = section["AccountNumber"],
                        Iban = section["Iban"],
                        AccountHolder = section["AccountHolder"],
                        AccountType = section["AccountType"],
                        AccountTier = section["AccountTier"],
                        Bank = section["Bank"],
                        SwiftCode = section["SwiftCode"],
                        Currency = section["Currency"],
                        Status = section["Status"]
                    })
                    .Where(a => string.Equals(NormalizeCurrency(a.Currency), currency, StringComparison.Ordinal))
                    .Where(a => string.IsNullOrWhiteSpace(a.Status) ||
                        string.Equals(a.Status, "ACTIVE", StringComparison.OrdinalIgnoreCase))
                    .Where(a => bankCodes.Any(b => BankMatches(b, a.Bank) || BankMatches(b, a.SwiftCode)))
                    .ToList();

                if (rows.Count == 0)
                {
                    provenance.Add("tier2: CoreLedger:Accounts contained no active bank/currency registration");
                    return null;
                }

                var designated = rows
                    .Where(a => HasAnyRoleMarker($"{a.AccountType} {a.AccountTier}", "settlement", "nostro", "primary", "default", "treasury"))
                    .OrderByDescending(a => HasAnyRoleMarker($"{a.AccountType} {a.AccountTier}", "settlement"))
                    .ThenByDescending(a => HasAnyRoleMarker($"{a.AccountType} {a.AccountTier}", "nostro"))
                    .ThenByDescending(a => HasAnyRoleMarker($"{a.AccountType} {a.AccountTier}", "primary", "default"))
                    .ThenByDescending(a => HasAnyRoleMarker($"{a.AccountType} {a.AccountTier}", "treasury"))
                    .ThenBy(a => a.Index)
                    .FirstOrDefault();
                var selected = designated ?? (rows.Count == 1 ? rows[0] : null);
                if (selected is null)
                {
                    provenance.Add("tier2: CoreLedger:Accounts bank/currency registrations were ambiguous and none was designated settlement/primary");
                    return null;
                }

                var accountReference = FirstNonBlank(selected.AccountNumber, selected.Iban, selected.AccountId);
                if (accountReference.Length == 0)
                {
                    provenance.Add("tier2: CoreLedger:Accounts selected registration had no account reference");
                    return null;
                }

                var selectionBasis = designated is not null
                    ? "designated settlement/nostro/primary/treasury registration"
                    : "sole registered bank/currency account";
                provenance.Add($"tier2: CoreLedger:Accounts registration {selected.AccountId ?? selected.Index.ToString()} auto-resolved for bank/currency using {selectionBasis}");
                return new BankRegisteredAccount(
                    accountReference,
                    $"{selected.Bank} {selected.AccountType} account {selected.AccountHolder}".Trim(),
                    $"configuration:CoreLedger:Accounts:{selected.AccountId ?? selected.Index.ToString()}");
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex,
                    "Configured CoreLedger account auto-resolution unavailable for bank {BankCode}, currency {Currency}; continuing fallback",
                    string.Join("|", bankCodes), currency);
                provenance.Add($"tier2: configured CoreLedger account lookup unavailable ({ex.GetType().Name}); fallback continued");
                return null;
            }
        }

        private async Task<BankRegisteredAccount?> TryResolveCurrencyDefaultAsync(
            string currency,
            List<string> provenance,
            CancellationToken ct)
        {
            try
            {
                var rows = await _context.GlAccountMappings
                    .AsNoTracking()
                    .Where(m => m.IsActive && m.Currency == currency &&
                        m.MappingType == GlAccountMappingEntity.MappingTypeCurrencyDefault)
                    .ToListAsync(ct);

                var row = rows
                    .Where(m => string.IsNullOrWhiteSpace(m.BankCode) || m.BankCode == "*")
                    .OrderByDescending(m => m.Priority)
                    .ThenByDescending(m => m.UpdatedAt)
                    .FirstOrDefault();
                if (row is not null)
                {
                    provenance.Add($"tier3: currency default mapping {row.Id} matched {currency}");
                    return new BankRegisteredAccount(row.AccountCode, row.AccountName, $"gl_account_mappings:{row.Id}");
                }
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex,
                    "Currency default GL lookup unavailable for currency {Currency}; checking configuration then suspense",
                    currency);
                provenance.Add($"tier3: currency default lookup unavailable ({ex.GetType().Name}); fallback continued");
            }

            var configured = NormalizeWhitespace(_configuration[$"GLPosting:CurrencyDefaults:{currency}:AccountCode"])
                ?? NormalizeWhitespace(_configuration[$"GLPosting:CurrencyDefaults:{currency}"]);
            if (configured is not null)
            {
                var configuredName = NormalizeWhitespace(_configuration[$"GLPosting:CurrencyDefaults:{currency}:AccountName"])
                    ?? $"{currency} default settlement clearing account";
                provenance.Add($"tier3: configured currency default resolved for {currency}");
                return new BankRegisteredAccount(configured, configuredName, $"configuration:GLPosting:CurrencyDefaults:{currency}");
            }

            return null;
        }

        private async Task<BankRegisteredAccount> ResolveSuspenseAsync(
            string currency,
            List<string> provenance,
            CancellationToken ct)
        {
            await TryEnsureSuspenseRegisteredAsync(currency, provenance, ct);

            try
            {
                var rows = await _context.GlAccountMappings
                    .AsNoTracking()
                    .Where(m => m.IsActive && m.MappingType == GlAccountMappingEntity.MappingTypeSuspense &&
                        (m.Currency == currency || m.Currency == "*"))
                    .ToListAsync(ct);

                var row = rows
                    .OrderByDescending(m => m.Currency == currency)
                    .ThenByDescending(m => m.Priority)
                    .ThenByDescending(m => m.UpdatedAt)
                    .FirstOrDefault();
                if (row is not null)
                {
                    provenance.Add($"tier4: registered suspense mapping {row.Id} selected");
                    return new BankRegisteredAccount(row.AccountCode, row.AccountName, $"gl_account_mappings:{row.Id}");
                }
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex,
                    "Registered suspense lookup unavailable for currency {Currency}; using configured/default suspense",
                    currency);
                provenance.Add($"tier4: registered suspense lookup unavailable ({ex.GetType().Name}); configured/default suspense used");
            }

            var configured = NormalizeWhitespace(_configuration["GLPosting:SuspenseAccount:AccountCode"])
                ?? NormalizeWhitespace(_configuration["GLPosting:SuspenseAccount"]);
            if (configured is not null)
            {
                var configuredName = NormalizeWhitespace(_configuration["GLPosting:SuspenseAccount:AccountName"])
                    ?? DefaultSuspenseAccountName;
                provenance.Add("tier4: configured suspense account selected");
                return new BankRegisteredAccount(configured, configuredName, "configuration:GLPosting:SuspenseAccount");
            }

            provenance.Add("tier4: built-in designated suspense constant selected because no registered/configured suspense row was readable");
            return new BankRegisteredAccount(DefaultSuspenseAccountCode, DefaultSuspenseAccountName, "constant:GL-SUSPENSE-UNALLOCATED");
        }

        private async Task TryEnsureSuspenseRegisteredAsync(
            string currency,
            List<string> provenance,
            CancellationToken ct)
        {
            GlAccountMappingEntity? registration = null;
            try
            {
                var exists = await _context.GlAccountMappings.AnyAsync(
                    m => m.MappingType == GlAccountMappingEntity.MappingTypeSuspense && m.IsActive &&
                        (m.Currency == "*" || m.Currency == currency), ct);
                if (exists)
                    return;

                var now = DateTime.UtcNow;
                registration = new GlAccountMappingEntity
                {
                    Id = "GLMAP-SUSPENSE-GLOBAL",
                    BankCode = null,
                    Currency = "*",
                    AccountCode = DefaultSuspenseAccountCode,
                    AccountName = DefaultSuspenseAccountName,
                    MappingType = GlAccountMappingEntity.MappingTypeSuspense,
                    Priority = 0,
                    IsActive = true,
                    CreatedAt = now,
                    UpdatedAt = now
                };
                _context.GlAccountMappings.Add(registration);
                await _context.SaveChangesAsync(ct);
                _context.Entry(registration).State = EntityState.Detached;
                provenance.Add("tier4: global suspense account registered idempotently in gl_account_mappings");
            }
            catch (Exception ex)
            {
                // A race with another instance inserting the same idempotent row, or a
                // database schema that has not yet received the migration, must never
                // block settlement posting. Detach the optimistic insertion so the
                // caller's later SaveChanges cannot replay a poisoned Added entry.
                if (registration is not null && _context.Entry(registration).State != EntityState.Detached)
                    _context.Entry(registration).State = EntityState.Detached;

                _logger.LogWarning(ex,
                    "Could not ensure global GL suspense registration for currency {Currency}; continuing with designated suspense fallback",
                    currency);
                provenance.Add($"tier4: suspense registration unavailable or already raced ({ex.GetType().Name}); fallback continued");
            }
        }

        private static GlAccountResolutionResult MappingResult(
            GlAccountMappingEntity mapping,
            int tierNumber,
            string tier,
            string originalReference,
            string? bankCode,
            string currency,
            IReadOnlyList<string> provenance)
            => Result(mapping.AccountCode, mapping.AccountName, tierNumber, tier,
                $"gl_account_mappings:{mapping.Id}", originalReference, bankCode, currency, provenance);

        private static GlAccountResolutionResult Result(
            string accountCode,
            string accountName,
            int tierNumber,
            string tier,
            string source,
            string originalReference,
            string? bankCode,
            string currency,
            IReadOnlyList<string> provenance)
            => new()
            {
                ResolvedAccountCode = accountCode,
                ResolvedAccountName = accountName,
                TierNumber = tierNumber,
                ResolutionTier = tier,
                ResolutionSource = source,
                OriginalAccountReference = originalReference,
                BankCode = bankCode ?? string.Empty,
                Currency = currency,
                Provenance = provenance
            };

        private static IReadOnlyList<string> BankIdentityValues(string? primary, IReadOnlyList<string>? aliases)
        {
            var values = new List<string>();
            void Add(string? value)
            {
                var normalized = NormalizeWhitespace(value);
                if (normalized is not null && !values.Contains(normalized, StringComparer.OrdinalIgnoreCase))
                    values.Add(normalized);
            }

            Add(primary);
            foreach (var alias in aliases ?? Array.Empty<string>())
                Add(alias);
            return values;
        }

        private static bool HasAnyRoleMarker(string? role, params string[] markers)
        {
            if (string.IsNullOrWhiteSpace(role))
                return false;
            return markers.Any(marker => role.Contains(marker, StringComparison.OrdinalIgnoreCase));
        }

        private static bool BankMatches(string? requestedBank, string? registeredBank)
        {
            var requested = NormalizeBank(requestedBank);
            var registered = NormalizeBank(registeredBank);
            if (requested.Length == 0 || registered.Length == 0)
                return false;
            if (requested == registered)
                return true;

            if (requested.Length >= 3 && registered.Length >= 3 &&
                (registered.Contains(requested, StringComparison.Ordinal) ||
                 requested.Contains(registered, StringComparison.Ordinal)))
                return true;

            var requestedTokens = SignificantTokens(requestedBank).ToHashSet(StringComparer.Ordinal);
            var registeredTokens = SignificantTokens(registeredBank).ToHashSet(StringComparer.Ordinal);
            // Require a multi-token signature for reordered/extended legal names.
            // A single generic token such as STANDARD or NATIONAL is not enough to
            // identify a money account and must fall through rather than mis-post.
            var overlapCount = requestedTokens.Intersect(registeredTokens).Count();
            if (overlapCount >= 2 && overlapCount == Math.Min(requestedTokens.Count, registeredTokens.Count))
                return true;

            // Handles canonical short bank codes such as FNB ↔ First National Bank.
            // Unlike semantic matching, the acronym includes institutional words such as BANK.
            var registeredInitials = new string(AllTokens(registeredBank).Select(t => t[0]).ToArray());
            if (registeredInitials.Length >= 3 && string.Equals(registeredInitials, requested, StringComparison.Ordinal))
                return true;

            var requestedInitials = new string(AllTokens(requestedBank).Select(t => t[0]).ToArray());
            return requestedInitials.Length >= 3 && string.Equals(requestedInitials, registered, StringComparison.Ordinal);
        }

        private static IEnumerable<string> AllTokens(string? value)
        {
            if (string.IsNullOrWhiteSpace(value))
                yield break;

            var current = new StringBuilder();
            foreach (var ch in value)
            {
                if (char.IsLetterOrDigit(ch))
                {
                    current.Append(char.ToUpperInvariant(ch));
                }
                else if (current.Length > 0)
                {
                    yield return current.ToString();
                    current.Clear();
                }
            }

            if (current.Length > 0)
                yield return current.ToString();
        }

        private static IEnumerable<string> SignificantTokens(string? value)
        {
            if (string.IsNullOrWhiteSpace(value))
                yield break;

            var current = new StringBuilder();
            foreach (var ch in value)
            {
                if (char.IsLetterOrDigit(ch))
                {
                    current.Append(char.ToUpperInvariant(ch));
                }
                else if (current.Length > 0)
                {
                    var token = current.ToString();
                    current.Clear();
                    if (!NoiseTokens.Contains(token, StringComparer.Ordinal))
                        yield return token;
                }
            }

            if (current.Length > 0)
            {
                var token = current.ToString();
                if (!NoiseTokens.Contains(token, StringComparer.Ordinal))
                    yield return token;
            }
        }

        private static string NormalizeBank(string? value)
        {
            if (string.IsNullOrWhiteSpace(value))
                return string.Empty;
            var builder = new StringBuilder(value.Length);
            foreach (var ch in value)
            {
                if (char.IsLetterOrDigit(ch))
                    builder.Append(char.ToUpperInvariant(ch));
            }
            return builder.ToString();
        }

        private static string NormalizeCurrency(string? currency)
            => string.IsNullOrWhiteSpace(currency) ? string.Empty : currency.Trim().ToUpperInvariant();

        private static string? NormalizeWhitespace(string? value)
            => string.IsNullOrWhiteSpace(value) ? null : value.Trim();

        private static string FirstNonBlank(params string?[] values)
            => values.FirstOrDefault(v => !string.IsNullOrWhiteSpace(v))?.Trim() ?? string.Empty;

        private sealed record BankRegisteredAccount(string AccountCode, string AccountName, string Source);
    }
}
