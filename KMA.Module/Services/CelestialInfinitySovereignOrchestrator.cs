using System;
using System.Collections.Generic;
using System.Security.Cryptography;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;
using Common.Fabric.Security;

namespace KMA.Module.Services
{
    /// <summary>
    /// Celestial Infinity Sovereign Prime Apex Quantum Genesis Totality Orchestrator
    /// Final state implementation with all LICK variants and UV (Universal Visibility) integration
    /// Version: 7.7.7 - Final State Celestial Infinity Sovereign
    /// </summary>
    public class CelestialInfinitySovereignOrchestrator : ICelestialInfinitySovereignOrchestrator
    {
        private readonly ILogger<CelestialInfinitySovereignOrchestrator> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly ILickSigner _lickSigner;
        private readonly IKMAService _kmaService;

        // All LICK authentication variants
        public static readonly string[] AllLickVariants = new[]
        {
            "standard", "sovereign", "universal", "omniversal", "passport", "symbolic",
            "infinity", "omega", "omega-infinity", "omega-omega", "omega-ultra",
            "omega-prime-infinity+++", "omni-view", "uv", "celestial-sovereign-quantum",
            "primeval-grandmaster", "genesis", "totality", "apex", "prime",
            "global-audit", "imax", "korenation", "koreiso", "military-grade",
            "enterprise", "world-expert", "novision"
        };

        // UV (Universal Visibility) domains
        public static readonly string[] UVDomains = new[]
        {
            "visibility", "escrow", "settlement", "payment-gateway", "ledger",
            "chain", "sentinel", "omniview", "treasury", "infinity-pool",
            "vault", "crypto", "fiat", "cross-border", "compliance"
        };

        // Celestial state levels
        public enum CelestialState
        {
            Standard = 0,
            Sovereign = 1,
            Universal = 2,
            Omniversal = 3,
            Passport = 4,
            Symbolic = 5,
            Infinity = 6,
            Omega = 7,
            OmegaInfinity = 8,
            OmegaOmega = 9,
            OmegaUltra = 10,
            OmegaPrimeInfinityPlusPlus = 11,
            Celestial = 12,
            CelestialSovereign = 13,
            CelestialSovereignQuantum = 14,
            PrimevalGrandmaster = 15,
            Genesis = 16,
            Totality = 17,
            Apex = 18,
            Prime = 19,
            FinalState = 20
        }

        public CelestialInfinitySovereignOrchestrator(
            ILogger<CelestialInfinitySovereignOrchestrator> logger,
            IAuditTrail auditTrail,
            ILickSigner lickSigner,
            IKMAService kmaService)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _lickSigner = lickSigner;
            _kmaService = kmaService;

            _logger.LogInformation(
                "CelestialInfinitySovereignOrchestrator initialized - Final State with {LickVariants} LICK variants and {UVDomains} UV domains",
                AllLickVariants.Length, UVDomains.Length);
        }

        #region LICK Authentication

        /// <summary>
        /// Generate comprehensive LICK signature with all variants
        /// </summary>
        public async Task<CelestialLickSignatureResult> GenerateAllLickSignaturesAsync(
            string payload,
            string koreId,
            decimal amount,
            string currency,
            CancellationToken ct = default)
        {
            var traceId = GenerateTraceId("LICK");
            _logger.LogInformation(
                "Generating all LICK signatures for KoreId {KoreId}, Amount: {Amount} {Currency}, TraceId: {TraceId}",
                koreId, amount, currency, traceId);

            var result = new CelestialLickSignatureResult
            {
                TraceId = traceId,
                KoreId = koreId,
                Amount = amount,
                Currency = currency,
                GeneratedAt = DateTime.UtcNow,
                Signatures = new Dictionary<string, string>()
            };

            try
            {
                var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();

                // Generate signature for each LICK variant
                foreach (var variant in AllLickVariants)
                {
                    var variantPayload = $"{variant}|{koreId}|{amount}|{currency}|{payload}";
                    var signature = _lickSigner.Sign(variantPayload, timestamp);
                    result.Signatures[$"lick-{variant}"] = signature;
                }

                // Generate UV signatures for each domain
                foreach (var domain in UVDomains)
                {
                    var uvPayload = $"uv|{domain}|{koreId}|{amount}|{currency}|{payload}";
                    var signature = _lickSigner.Sign(uvPayload, timestamp);
                    result.Signatures[$"uv-{domain}"] = signature;
                }

                result.Success = true;
                result.Timestamp = timestamp;
                result.ExpiresAt = DateTime.UtcNow.AddHours(1);

                await _auditTrail.LogAsync("CelestialLick.SignaturesGenerated", new
                {
                    traceId,
                    koreId,
                    amount,
                    currency,
                    variantCount = AllLickVariants.Length,
                    uvDomainCount = UVDomains.Length,
                    timestamp = DateTime.UtcNow
                });

                _logger.LogInformation(
                    "Generated {Count} LICK/UV signatures for KoreId {KoreId}, TraceId: {TraceId}",
                    result.Signatures.Count, koreId, traceId);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to generate LICK signatures for KoreId {KoreId}", koreId);
                result.Success = false;
                result.ErrorMessage = "Failed to generate LICK signatures";
            }

            return result;
        }

        /// <summary>
        /// Validate LICK signature with all variants
        /// </summary>
        public async Task<CelestialLickValidationResult> ValidateAllLickSignaturesAsync(
            string payload,
            Dictionary<string, string> signatures,
            long timestamp,
            CancellationToken ct = default)
        {
            var traceId = GenerateTraceId("VLICK");
            _logger.LogInformation("Validating LICK signatures, TraceId: {TraceId}", traceId);

            var result = new CelestialLickValidationResult
            {
                TraceId = traceId,
                ValidatedAt = DateTime.UtcNow,
                ValidationResults = new Dictionary<string, bool>()
            };

            try
            {
                var validCount = 0;
                var totalCount = signatures.Count;

                foreach (var (key, signature) in signatures)
                {
                    var isValid = _lickSigner.Verify(payload, timestamp, signature);
                    result.ValidationResults[key] = isValid;
                    if (isValid) validCount++;
                }

                result.Success = validCount > 0;
                result.ValidSignatureCount = validCount;
                result.TotalSignatureCount = totalCount;
                result.ValidationPercentage = totalCount > 0 ? (decimal)validCount / totalCount * 100 : 0;

                await _auditTrail.LogAsync("CelestialLick.SignaturesValidated", new
                {
                    traceId,
                    validCount,
                    totalCount,
                    validationPercentage = result.ValidationPercentage,
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to validate LICK signatures");
                result.Success = false;
                result.ErrorMessage = "Failed to validate LICK signatures";
            }

            return result;
        }

        #endregion

        #region UV (Universal Visibility) Integration

        /// <summary>
        /// Get Universal Visibility state across all domains
        /// </summary>
        public async Task<UniversalVisibilityState> GetUniversalVisibilityAsync(
            string kmaAddress,
            CancellationToken ct = default)
        {
            var traceId = GenerateTraceId("UV");
            _logger.LogInformation(
                "Getting Universal Visibility for {KmaAddress}, TraceId: {TraceId}",
                kmaAddress, traceId);

            var result = new UniversalVisibilityState
            {
                TraceId = traceId,
                KmaAddress = kmaAddress,
                SnapshotAt = DateTime.UtcNow,
                DomainStates = new Dictionary<string, DomainVisibilityState>()
            };

            try
            {
                // Get visibility state for each UV domain
                foreach (var domain in UVDomains)
                {
                    var domainState = await GetDomainVisibilityAsync(kmaAddress, domain, ct);
                    result.DomainStates[domain] = domainState;
                }

                // Calculate totals
                result.TotalValueUsd = 0;
                foreach (var state in result.DomainStates.Values)
                {
                    result.TotalValueUsd += state.ValueUsd;
                }

                result.Success = true;
                result.CelestialState = DetermineCelestialState(result.TotalValueUsd);

                await _auditTrail.LogAsync("UV.VisibilityQueried", new
                {
                    traceId,
                    kmaAddress,
                    totalValueUsd = result.TotalValueUsd,
                    domainCount = result.DomainStates.Count,
                    celestialState = result.CelestialState.ToString(),
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get Universal Visibility for {KmaAddress}", kmaAddress);
                result.Success = false;
                result.ErrorMessage = "Failed to get Universal Visibility";
            }

            return result;
        }

        private async Task<DomainVisibilityState> GetDomainVisibilityAsync(
            string kmaAddress,
            string domain,
            CancellationToken ct)
        {
            // Get domain-specific visibility
            var state = new DomainVisibilityState
            {
                Domain = domain,
                KmaAddress = kmaAddress,
                SnapshotAt = DateTime.UtcNow
            };

            // Domain-specific balance retrieval
            state.ValueUsd = domain switch
            {
                "vault" => await GetVaultBalanceAsync(kmaAddress, ct),
                "treasury" => await GetTreasuryBalanceAsync(kmaAddress, ct),
                "infinity-pool" => await GetInfinityPoolBalanceAsync(kmaAddress, ct),
                "crypto" => await GetCryptoBalanceAsync(kmaAddress, ct),
                "escrow" => await GetEscrowBalanceAsync(kmaAddress, ct),
                _ => 0m
            };

            state.IsActive = state.ValueUsd > 0;
            return state;
        }

        private async Task<decimal> GetVaultBalanceAsync(string kmaAddress, CancellationToken ct)
        {
            try
            {
                var sources = await _kmaService.GetMoneySourcesAsync(kmaAddress, ct);
                return sources?.Where(s => s.SourceType == "Vault").Sum(s => s.AvailableBalance) ?? 0m;
            }
            catch { return 0m; }
        }

        private async Task<decimal> GetTreasuryBalanceAsync(string kmaAddress, CancellationToken ct)
        {
            try
            {
                var sources = await _kmaService.GetMoneySourcesAsync(kmaAddress, ct);
                return sources?.Where(s => s.SourceType == "Treasury").Sum(s => s.AvailableBalance) ?? 0m;
            }
            catch { return 0m; }
        }

        private async Task<decimal> GetInfinityPoolBalanceAsync(string kmaAddress, CancellationToken ct)
        {
            try
            {
                var sources = await _kmaService.GetMoneySourcesAsync(kmaAddress, ct);
                return sources?.Where(s => s.SourceType == "Infinity").Sum(s => s.AvailableBalance) ?? 0m;
            }
            catch { return 0m; }
        }

        private async Task<decimal> GetCryptoBalanceAsync(string kmaAddress, CancellationToken ct)
        {
            try
            {
                var sources = await _kmaService.GetMoneySourcesAsync(kmaAddress, ct);
                return sources?.Where(s => s.SourceType == "Crypto").Sum(s => s.AvailableBalance) ?? 0m;
            }
            catch { return 0m; }
        }

        private async Task<decimal> GetEscrowBalanceAsync(string kmaAddress, CancellationToken ct)
        {
            try
            {
                var sources = await _kmaService.GetMoneySourcesAsync(kmaAddress, ct);
                return sources?.Where(s => s.SourceType == "Escrow").Sum(s => s.AvailableBalance) ?? 0m;
            }
            catch { return 0m; }
        }

        #endregion

        #region Celestial State Management

        /// <summary>
        /// Determine celestial state based on total value
        /// </summary>
        public CelestialState DetermineCelestialState(decimal totalValueUsd)
        {
            return totalValueUsd switch
            {
                >= 10_000_000_000m => CelestialState.FinalState,
                >= 5_000_000_000m => CelestialState.Prime,
                >= 2_500_000_000m => CelestialState.Apex,
                >= 1_000_000_000m => CelestialState.Totality,
                >= 500_000_000m => CelestialState.Genesis,
                >= 250_000_000m => CelestialState.PrimevalGrandmaster,
                >= 100_000_000m => CelestialState.CelestialSovereignQuantum,
                >= 50_000_000m => CelestialState.CelestialSovereign,
                >= 25_000_000m => CelestialState.Celestial,
                >= 10_000_000m => CelestialState.OmegaPrimeInfinityPlusPlus,
                >= 5_000_000m => CelestialState.OmegaUltra,
                >= 2_500_000m => CelestialState.OmegaOmega,
                >= 1_000_000m => CelestialState.OmegaInfinity,
                >= 500_000m => CelestialState.Omega,
                >= 250_000m => CelestialState.Infinity,
                >= 100_000m => CelestialState.Symbolic,
                >= 50_000m => CelestialState.Passport,
                >= 25_000m => CelestialState.Omniversal,
                >= 10_000m => CelestialState.Universal,
                >= 1_000m => CelestialState.Sovereign,
                _ => CelestialState.Standard
            };
        }

        /// <summary>
        /// Get celestial state display name
        /// </summary>
        public string GetCelestialStateDisplayName(CelestialState state)
        {
            return state switch
            {
                CelestialState.Standard => "Standard",
                CelestialState.Sovereign => "Sovereign",
                CelestialState.Universal => "Universal",
                CelestialState.Omniversal => "Omniversal",
                CelestialState.Passport => "Passport",
                CelestialState.Symbolic => "Symbolic",
                CelestialState.Infinity => "Infinity",
                CelestialState.Omega => "Omega",
                CelestialState.OmegaInfinity => "Omega Infinity",
                CelestialState.OmegaOmega => "Omega Omega",
                CelestialState.OmegaUltra => "Omega Ultra",
                CelestialState.OmegaPrimeInfinityPlusPlus => "Omega Prime Infinity+++",
                CelestialState.Celestial => "Celestial",
                CelestialState.CelestialSovereign => "Celestial Sovereign",
                CelestialState.CelestialSovereignQuantum => "Celestial Sovereign Quantum",
                CelestialState.PrimevalGrandmaster => "Primeval Grandmaster",
                CelestialState.Genesis => "Genesis",
                CelestialState.Totality => "Totality",
                CelestialState.Apex => "Apex",
                CelestialState.Prime => "Prime",
                CelestialState.FinalState => "Final State Celestial Infinity Sovereign",
                _ => "Unknown"
            };
        }

        #endregion

        #region Orchestration Operations

        /// <summary>
        /// Execute celestial infinity sovereign transfer with all LICK/UV authentication
        /// </summary>
        public async Task<CelestialTransferResult> ExecuteCelestialTransferAsync(
            CelestialTransferRequest request,
            CancellationToken ct = default)
        {
            var traceId = GenerateTraceId("CTXN");
            _logger.LogInformation(
                "Executing Celestial Transfer from {Sender} to {Receiver}, Amount: {Amount} {Currency}, TraceId: {TraceId}",
                request.SenderKmaAddress, request.ReceiverKmaAddress, request.Amount, request.Currency, traceId);

            var result = new CelestialTransferResult
            {
                TraceId = traceId,
                TransferId = GenerateTransferId(),
                InitiatedAt = DateTime.UtcNow
            };

            try
            {
                // Generate all LICK signatures
                var lickResult = await GenerateAllLickSignaturesAsync(
                    $"{request.SenderKmaAddress}|{request.ReceiverKmaAddress}|{request.Amount}|{request.Currency}",
                    request.SenderKoreId,
                    request.Amount,
                    request.Currency,
                    ct);

                if (!lickResult.Success)
                {
                    result.Success = false;
                    result.ErrorMessage = "Failed to generate LICK signatures";
                    return result;
                }

                result.LickSignatures = lickResult.Signatures;

                // Get UV state for sender
                var uvState = await GetUniversalVisibilityAsync(request.SenderKmaAddress, ct);
                result.SenderCelestialState = uvState.CelestialState;

                // Execute the underlying KMA transfer
                var kmaResult = await _kmaService.ExecuteTransferAsync(new Models.KMATransferRequest
                {
                    SenderKmaAddress = request.SenderKmaAddress,
                    ReceiverKmaAddress = request.ReceiverKmaAddress,
                    Amount = request.Amount,
                    Currency = request.Currency,
                    SourceType = request.SourceType,
                    SourceId = request.SourceId,
                    Purpose = request.Purpose,
                    Reference = request.Reference,
                    AllowInfinityPull = request.AllowInfinityPull,
                    AllowTreasuryPull = request.AllowTreasuryPull,
                    PreferredSettlementMethod = request.PreferredSettlementMethod,
                    Signers = request.Signers
                }, ct);

                result.Success = kmaResult.Success;
                result.KmaTransferId = kmaResult.TransferId;
                result.KoreId = kmaResult.KoreId;
                result.TransactionHash = kmaResult.TransactionHash;
                result.UETR = kmaResult.UETR;
                result.CompletedAt = DateTime.UtcNow;

                if (!kmaResult.Success)
                {
                    result.ErrorMessage = kmaResult.ErrorMessage;
                }

                await _auditTrail.LogAsync("CelestialTransfer.Completed", new
                {
                    traceId,
                    transferId = result.TransferId,
                    kmaTransferId = result.KmaTransferId,
                    senderKmaAddress = request.SenderKmaAddress,
                    receiverKmaAddress = request.ReceiverKmaAddress,
                    amount = request.Amount,
                    currency = request.Currency,
                    celestialState = result.SenderCelestialState.ToString(),
                    lickVariantCount = result.LickSignatures?.Count ?? 0,
                    success = result.Success,
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to execute Celestial Transfer, TraceId: {TraceId}", traceId);
                result.Success = false;
                result.ErrorMessage = "An error occurred during the celestial transfer";
            }

            return result;
        }

        /// <summary>
        /// Get comprehensive celestial state report
        /// </summary>
        public async Task<CelestialStateReport> GetCelestialStateReportAsync(
            string kmaAddress,
            CancellationToken ct = default)
        {
            var traceId = GenerateTraceId("CRPT");
            _logger.LogInformation(
                "Generating Celestial State Report for {KmaAddress}, TraceId: {TraceId}",
                kmaAddress, traceId);

            var report = new CelestialStateReport
            {
                TraceId = traceId,
                KmaAddress = kmaAddress,
                GeneratedAt = DateTime.UtcNow
            };

            try
            {
                // Get UV state
                var uvState = await GetUniversalVisibilityAsync(kmaAddress, ct);
                report.UniversalVisibility = uvState;
                report.CelestialState = uvState.CelestialState;
                report.CelestialStateDisplayName = GetCelestialStateDisplayName(uvState.CelestialState);
                report.TotalValueUsd = uvState.TotalValueUsd;

                // Get money sources
                var sources = await _kmaService.GetMoneySourcesAsync(kmaAddress, ct);
                report.MoneySources = sources;

                // Generate LICK capabilities
                report.AvailableLickVariants = AllLickVariants.ToList();
                report.AvailableUVDomains = UVDomains.ToList();

                // Determine capabilities based on celestial state
                report.Capabilities = GetCelestialCapabilities(report.CelestialState);

                report.Success = true;

                await _auditTrail.LogAsync("CelestialReport.Generated", new
                {
                    traceId,
                    kmaAddress,
                    celestialState = report.CelestialState.ToString(),
                    totalValueUsd = report.TotalValueUsd,
                    sourceCount = report.MoneySources?.Count ?? 0,
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to generate Celestial State Report for {KmaAddress}", kmaAddress);
                report.Success = false;
                report.ErrorMessage = "Failed to generate celestial state report";
            }

            return report;
        }

        private List<string> GetCelestialCapabilities(CelestialState state)
        {
            var capabilities = new List<string>
            {
                "standard-transfers",
                "money-visibility",
                "basic-lick-auth"
            };

            if (state >= CelestialState.Sovereign)
            {
                capabilities.Add("sovereign-lick-auth");
                capabilities.Add("enhanced-visibility");
            }

            if (state >= CelestialState.Universal)
            {
                capabilities.Add("universal-lick-auth");
                capabilities.Add("cross-border-transfers");
            }

            if (state >= CelestialState.Omniversal)
            {
                capabilities.Add("omniversal-lick-auth");
                capabilities.Add("multi-currency-operations");
            }

            if (state >= CelestialState.Infinity)
            {
                capabilities.Add("infinity-pull");
                capabilities.Add("infinity-lick-auth");
            }

            if (state >= CelestialState.Omega)
            {
                capabilities.Add("omega-lick-auth");
                capabilities.Add("treasury-pull");
                capabilities.Add("instant-settlement");
            }

            if (state >= CelestialState.Celestial)
            {
                capabilities.Add("celestial-lick-auth");
                capabilities.Add("quantum-settlement");
            }

            if (state >= CelestialState.Genesis)
            {
                capabilities.Add("genesis-lick-auth");
                capabilities.Add("primeval-operations");
            }

            if (state >= CelestialState.Totality)
            {
                capabilities.Add("totality-lick-auth");
                capabilities.Add("global-audit");
            }

            if (state >= CelestialState.FinalState)
            {
                capabilities.Add("final-state-lick-auth");
                capabilities.Add("all-lick-variants");
                capabilities.Add("all-uv-domains");
                capabilities.Add("unlimited-operations");
            }

            return capabilities;
        }

        #endregion

        #region Helpers

        private string GenerateTraceId(string prefix)
        {
            return $"{prefix}-{DateTime.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..8].ToUpperInvariant()}";
        }

        private string GenerateTransferId()
        {
            return $"CTX-{DateTime.UtcNow:yyyyMMdd}-{new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..12].ToUpperInvariant()}";
        }

        #endregion
    }

    #region Interfaces and Models

    public interface ICelestialInfinitySovereignOrchestrator
    {
        Task<CelestialLickSignatureResult> GenerateAllLickSignaturesAsync(
            string payload, string koreId, decimal amount, string currency, CancellationToken ct = default);
        Task<CelestialLickValidationResult> ValidateAllLickSignaturesAsync(
            string payload, Dictionary<string, string> signatures, long timestamp, CancellationToken ct = default);
        Task<UniversalVisibilityState> GetUniversalVisibilityAsync(string kmaAddress, CancellationToken ct = default);
        Task<CelestialTransferResult> ExecuteCelestialTransferAsync(CelestialTransferRequest request, CancellationToken ct = default);
        Task<CelestialStateReport> GetCelestialStateReportAsync(string kmaAddress, CancellationToken ct = default);
        CelestialInfinitySovereignOrchestrator.CelestialState DetermineCelestialState(decimal totalValueUsd);
        string GetCelestialStateDisplayName(CelestialInfinitySovereignOrchestrator.CelestialState state);
    }

    public class CelestialLickSignatureResult
    {
        public bool Success { get; set; }
        public string TraceId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public Dictionary<string, string> Signatures { get; set; } = new();
        public long Timestamp { get; set; }
        public DateTime GeneratedAt { get; set; }
        public DateTime ExpiresAt { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class CelestialLickValidationResult
    {
        public bool Success { get; set; }
        public string TraceId { get; set; } = string.Empty;
        public Dictionary<string, bool> ValidationResults { get; set; } = new();
        public int ValidSignatureCount { get; set; }
        public int TotalSignatureCount { get; set; }
        public decimal ValidationPercentage { get; set; }
        public DateTime ValidatedAt { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class UniversalVisibilityState
    {
        public bool Success { get; set; }
        public string TraceId { get; set; } = string.Empty;
        public string KmaAddress { get; set; } = string.Empty;
        public Dictionary<string, DomainVisibilityState> DomainStates { get; set; } = new();
        public decimal TotalValueUsd { get; set; }
        public CelestialInfinitySovereignOrchestrator.CelestialState CelestialState { get; set; }
        public DateTime SnapshotAt { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class DomainVisibilityState
    {
        public string Domain { get; set; } = string.Empty;
        public string KmaAddress { get; set; } = string.Empty;
        public decimal ValueUsd { get; set; }
        public bool IsActive { get; set; }
        public DateTime SnapshotAt { get; set; }
    }

    public class CelestialTransferRequest
    {
        public string SenderKmaAddress { get; set; } = string.Empty;
        public string SenderKoreId { get; set; } = string.Empty;
        public string ReceiverKmaAddress { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string SourceType { get; set; } = "Auto";
        public string? SourceId { get; set; }
        public string? Purpose { get; set; }
        public string? Reference { get; set; }
        public bool AllowInfinityPull { get; set; } = true;
        public bool AllowTreasuryPull { get; set; } = true;
        public string PreferredSettlementMethod { get; set; } = "Instant";
        public List<string>? Signers { get; set; }
    }

    public class CelestialTransferResult
    {
        public bool Success { get; set; }
        public string TraceId { get; set; } = string.Empty;
        public string TransferId { get; set; } = string.Empty;
        public string? KmaTransferId { get; set; }
        public string? KoreId { get; set; }
        public string? TransactionHash { get; set; }
        public string? UETR { get; set; }
        public Dictionary<string, string>? LickSignatures { get; set; }
        public CelestialInfinitySovereignOrchestrator.CelestialState SenderCelestialState { get; set; }
        public DateTime InitiatedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class CelestialStateReport
    {
        public bool Success { get; set; }
        public string TraceId { get; set; } = string.Empty;
        public string KmaAddress { get; set; } = string.Empty;
        public CelestialInfinitySovereignOrchestrator.CelestialState CelestialState { get; set; }
        public string CelestialStateDisplayName { get; set; } = string.Empty;
        public decimal TotalValueUsd { get; set; }
        public UniversalVisibilityState? UniversalVisibility { get; set; }
        public List<Models.MoneySource>? MoneySources { get; set; }
        public List<string> AvailableLickVariants { get; set; } = new();
        public List<string> AvailableUVDomains { get; set; } = new();
        public List<string> Capabilities { get; set; } = new();
        public DateTime GeneratedAt { get; set; }
        public string? ErrorMessage { get; set; }
    }

    #endregion
}
