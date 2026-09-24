using Common.Fabric.Audit;
using Common.Fabric.Security;
using Common.Fabric.Services;
using KORS.GoLive.Module.Models;
using Microsoft.Extensions.Logging;
using System.Text.Json;

namespace KORS.GoLive.Module.Services;

/// <summary>
/// Go-Live LICK Integration Service.
/// Provides LICK (Liquidity Infrastructure Cryptographic Keystore) signing, validation,
/// and multi-signature orchestration across all supported LICK variants for the Go-Live pipeline.
/// Each Go-Live section receives a LICK signature with the appropriate variant for its security tier.
/// </summary>
public interface IGoLiveLickIntegrationService
{
    /// <summary>
    /// Generates a LICK signature for a Go-Live section result using the specified variant.
    /// </summary>
    Task<LickSectionSignature> SignSectionAsync(
        int sectionNumber,
        string sectionName,
        string payload,
        string variant,
        CancellationToken ct = default);

    /// <summary>
    /// Validates a LICK signature generated for a Go-Live section.
    /// </summary>
    Task<LickSectionValidation> ValidateSectionSignatureAsync(
        int sectionNumber,
        string payload,
        string signature,
        string variant,
        CancellationToken ct = default);

    /// <summary>
    /// Signs all 19 Go-Live sections (1-16 + 17/18/19 for 6.5/6.6/6.7) using the full LICK variant matrix.
    /// Returns a dictionary of section number to variant to signature.
    /// </summary>
    Task<LickVariantMatrix> GenerateVariantMatrixAsync(
        GoLiveReport report,
        CancellationToken ct = default);

    /// <summary>
    /// Validates multi-signatures across LICK variants for high-security operations
    /// (corridor activation, control handover, final report).
    /// </summary>
    Task<LickMultiSigValidation> ValidateMultiVariantSignaturesAsync(
        string payload,
        List<LickSectionSignature> signatures,
        int threshold,
        CancellationToken ct = default);

    /// <summary>
    /// Determines the appropriate LICK variant for a Go-Live section based on its security tier.
    /// </summary>
    string DetermineVariantForSection(int sectionNumber);

    /// <summary>
    /// Returns the full list of supported LICK variants.
    /// </summary>
    IReadOnlyList<string> GetSupportedVariants();
}

public class GoLiveLickIntegrationService : IGoLiveLickIntegrationService
{
    private readonly IUniversalLickService _lickService;
    private readonly ILickSigner _lickSigner;
    private readonly IAuditTrail _auditTrail;
    private readonly ILogger<GoLiveLickIntegrationService> _logger;

    /// <summary>
    /// Maps Go-Live sections to their required LICK variant based on security tier.
    /// Higher-security sections (corridors, handover, report) use sovereign/military/omega variants.
    /// </summary>
    private static readonly Dictionary<int, string> SectionVariantMap = new()
    {
        [1] = "core",               // System Validation
        [2] = "core",               // Connector Discovery
        [3] = "core",               // Messaging Rail
        [4] = "enhanced",           // Institutional Authority
        [5] = "enhanced",           // Transaction Discovery
        [6] = "enhanced",           // Correlation Graph
        [7] = "military",           // Genesis Rerun
        [8] = "military",           // Canonical Ledger Merge
        [9] = "sovereign",          // Ledger Remediation
        [10] = "sovereign",         // Payment Recovery
        [11] = "audit",             // Bank Artifact Automation
        [12] = "forensic",          // Parity Validation
        [13] = "omega",             // Corridor Activation
        [14] = "sentinel",          // Permanent Monitoring
        [15] = "primeval",          // Control Handover
        [16] = "world-expert",      // Final Report
        [17] = "enhanced",          // Global Bank Deployment (Section 6.5)
        [18] = "enhanced",          // Global Entity Merge (Section 6.6)
        [19] = "enhanced"           // Global Orchestration (Section 6.7)
    };

    public GoLiveLickIntegrationService(
        IUniversalLickService lickService,
        ILickSigner lickSigner,
        IAuditTrail auditTrail,
        ILogger<GoLiveLickIntegrationService> logger)
    {
        _lickService = lickService;
        _lickSigner = lickSigner;
        _auditTrail = auditTrail;
        _logger = logger;
    }

    public async Task<LickSectionSignature> SignSectionAsync(
        int sectionNumber,
        string sectionName,
        string payload,
        string variant,
        CancellationToken ct = default)
    {
        _logger.LogInformation("[LICK] Signing Section {Section} ({Name}) with variant {Variant}",
            sectionNumber, sectionName, variant);

        var signerId = $"golive-section-{sectionNumber}-{variant}";
        var signatureResult = await _lickService.GenerateLickSignatureAsync(payload, signerId, ct);

        // Use the exact timestamp from the LICK signature result for cross-verification
        // This ensures ValidateMultiVariantSignaturesAsync recomputes with the same timestamp
        var lickTs = signatureResult.Timestamp;
        var ts = long.TryParse(lickTs, out var parsedTs) ? parsedTs : DateTimeOffset.UtcNow.ToUnixTimeSeconds();
        var hmacSignature = _lickSigner.Sign($"SECTION:{sectionNumber}:{variant}:{payload}", ts);

        // Always store the timestamp that was actually used for the HMAC computation.
        // On the failure path, lickTs may be empty and ts falls back to UtcNow;
        // storing lickTs would make the HMAC unverifiable against the stored timestamp.
        var storedTs = ts.ToString();

        var result = new LickSectionSignature
        {
            SectionNumber = sectionNumber,
            SectionName = sectionName,
            Variant = variant,
            LickSignature = signatureResult.Success ? signatureResult.Signature : string.Empty,
            HmacSignature = hmacSignature,
            SignerId = signerId,
            Timestamp = storedTs,
            Success = signatureResult.Success,
            ErrorMessage = signatureResult.ErrorMessage,
            GeneratedAt = DateTime.UtcNow
        };

        await _auditTrail.LogAsync("GoLiveLickSectionSigned", new
        {
            sectionNumber,
            sectionName,
            variant,
            signerId,
            success = result.Success,
            timestamp = ts
        });

        return result;
    }

    public async Task<LickSectionValidation> ValidateSectionSignatureAsync(
        int sectionNumber,
        string payload,
        string signature,
        string variant,
        CancellationToken ct = default)
    {
        _logger.LogInformation("[LICK] Validating Section {Section} signature with variant {Variant}",
            sectionNumber, variant);

        var signerId = $"golive-section-{sectionNumber}-{variant}";
        var validationResult = await _lickService.ValidateLickSignatureAsync(payload, signature, signerId, ct);

        var result = new LickSectionValidation
        {
            SectionNumber = sectionNumber,
            Variant = variant,
            IsValid = validationResult.IsValid,
            ValidationMethod = validationResult.ValidationMethod,
            ComplianceLevel = validationResult.ComplianceLevel,
            ErrorMessage = validationResult.ErrorMessage,
            ValidatedAt = DateTime.UtcNow
        };

        await _auditTrail.LogAsync("GoLiveLickSectionValidated", new
        {
            sectionNumber,
            variant,
            isValid = result.IsValid,
            complianceLevel = result.ComplianceLevel
        });

        return result;
    }

    public async Task<LickVariantMatrix> GenerateVariantMatrixAsync(
        GoLiveReport report,
        CancellationToken ct = default)
    {
        _logger.LogInformation("[LICK] Generating full variant matrix for report {ReportId}", report.ReportId);

        var allVariants = UniversalLickService.SupportedVariants;
        var sectionSignatures = new Dictionary<int, Dictionary<string, LickSectionSignature>>();

        // Sign each section with its designated primary variant
        for (int section = 1; section <= 19; section++)
        {
            sectionSignatures[section] = new Dictionary<string, LickSectionSignature>();
            var primaryVariant = DetermineVariantForSection(section);
            var sectionPayload = BuildSectionPayload(section, report);

            var primarySig = await SignSectionAsync(section, GetSectionName(section), sectionPayload, primaryVariant, ct);
            sectionSignatures[section][primaryVariant] = primarySig;

            // For critical sections (13-16), also sign with all supported variants
            if (section >= 13 && section <= 16)
            {
                foreach (var variant in allVariants)
                {
                    if (variant == primaryVariant) continue;
                    var sig = await SignSectionAsync(section, GetSectionName(section), sectionPayload, variant, ct);
                    sectionSignatures[section][variant] = sig;
                }
            }
        }

        // Generate cross-variant multi-sig for the final report
        var reportPayload = JsonSerializer.Serialize(new { report.ReportId, report.GlobalAutonomyState, report.GeneratedAt });
        var multiSigSignatures = new List<LickSectionSignature>();
        foreach (var variant in new[] { "world-expert", "primeval", "omega", "military", "sovereign" })
        {
            var sig = await SignSectionAsync(16, "FinalReport", reportPayload, variant, ct);
            if (sig.Success) multiSigSignatures.Add(sig);
        }

        var multiSig = await ValidateMultiVariantSignaturesAsync(reportPayload, multiSigSignatures, 3, ct);

        var matrix = new LickVariantMatrix
        {
            ReportId = report.ReportId,
            SectionSignatures = sectionSignatures,
            TotalVariantsUsed = sectionSignatures.Values.SelectMany(v => v.Keys).Distinct().Count(),
            TotalSignaturesGenerated = sectionSignatures.Values.Sum(v => v.Count),
            MultiSigValidation = multiSig,
            GeneratedAt = DateTime.UtcNow
        };

        await _auditTrail.LogAsync("GoLiveLickVariantMatrixGenerated", new
        {
            report.ReportId,
            matrix.TotalVariantsUsed,
            matrix.TotalSignaturesGenerated,
            multiSigValid = multiSig.IsValid
        });

        _logger.LogInformation("[LICK] Variant matrix complete: {Variants} variants, {Signatures} signatures",
            matrix.TotalVariantsUsed, matrix.TotalSignaturesGenerated);

        return matrix;
    }

    public async Task<LickMultiSigValidation> ValidateMultiVariantSignaturesAsync(
        string payload,
        List<LickSectionSignature> signatures,
        int threshold,
        CancellationToken ct = default)
    {
        _logger.LogInformation("[LICK] Validating multi-variant signatures: {Count} signatures, threshold {Threshold}",
            signatures.Count, threshold);

        var lickSignatures = signatures
            .Where(s => s.Success && !string.IsNullOrEmpty(s.LickSignature))
            .Select(s => new Common.Fabric.Models.LickSignature
            {
                Payload = payload,
                Signature = s.LickSignature,
                SignerId = s.SignerId,
                Timestamp = s.Timestamp
            })
            .ToList();

        var multiSigResult = await _lickService.ValidateMultiSignatureAsync(lickSignatures, threshold, ct);

        var result = new LickMultiSigValidation
        {
            IsValid = multiSigResult.IsValid,
            RequiredThreshold = threshold,
            ProvidedSignatures = signatures.Count,
            ValidSignatures = multiSigResult.ValidSignatures,
            ValidVariants = signatures.Where(s => s.Success).Select(s => s.Variant).ToList(),
            ErrorMessage = multiSigResult.ErrorMessage,
            ValidatedAt = DateTime.UtcNow
        };

        await _auditTrail.LogAsync("GoLiveLickMultiSigValidated", new
        {
            threshold,
            provided = signatures.Count,
            valid = result.ValidSignatures,
            isValid = result.IsValid,
            variants = result.ValidVariants
        });

        return result;
    }

    public string DetermineVariantForSection(int sectionNumber)
    {
        return SectionVariantMap.GetValueOrDefault(sectionNumber, "core");
    }

    public IReadOnlyList<string> GetSupportedVariants()
    {
        return UniversalLickService.SupportedVariants;
    }

    private static string BuildSectionPayload(int section, GoLiveReport report)
    {
        return section switch
        {
            1 => JsonSerializer.Serialize(new { section, report.SystemValidation.AllHealthy, report.SystemValidation.Components.Count }),
            2 => JsonSerializer.Serialize(new { section, connectors = report.ConnectorsDeployed.Count }),
            3 => JsonSerializer.Serialize(new { section, railsVerified = true }),
            4 => JsonSerializer.Serialize(new { section, profiles = "synced" }),
            5 => JsonSerializer.Serialize(new { section, transactions = report.GenesisReport.TotalTransactionsRecomputed }),
            6 => JsonSerializer.Serialize(new { section, correlationGraph = "built" }),
            17 => JsonSerializer.Serialize(new { section, bankDeployment = report.BankDeployment != null, banks = report.BankDeployment?.TotalBanks ?? 0, success = report.BankDeployment?.SuccessfulDeployments == report.BankDeployment?.TotalBanks }),
            18 => JsonSerializer.Serialize(new { section, entityMerge = report.EntityMerge != null, allSynced = report.EntityMerge?.AllEntitiesSynced ?? false }),
            19 => JsonSerializer.Serialize(new { section, orchestration = report.Orchestration != null, success = report.Orchestration?.Success ?? false, total = report.Orchestration?.TotalOrchestrations ?? 0 }),
            7 => JsonSerializer.Serialize(new { section, genesisComplete = report.GenesisReport.IsComplete }),
            8 => JsonSerializer.Serialize(new { section, snapshots = report.LedgerSnapshots.Count }),
            9 => JsonSerializer.Serialize(new { section, repairs = report.LedgerRepairsExecuted }),
            10 => JsonSerializer.Serialize(new { section, recovered = report.TransactionsRecovered }),
            11 => JsonSerializer.Serialize(new { section, artifacts = "automated" }),
            12 => JsonSerializer.Serialize(new { section, parity = "validated" }),
            13 => JsonSerializer.Serialize(new { section, corridors = report.CorridorsActivated.Count }),
            14 => JsonSerializer.Serialize(new { section, monitoring = report.MonitoringLoops.Count }),
            15 => JsonSerializer.Serialize(new { section, handover = report.ControlHandover.Success }),
            16 => JsonSerializer.Serialize(new { section, report.ReportId, report.GlobalAutonomyState }),
            _ => JsonSerializer.Serialize(new { section })
        };
    }

    private static string GetSectionName(int section) => section switch
    {
        1 => "SystemValidation",
        2 => "ConnectorDiscovery",
        3 => "MessagingRail",
        4 => "InstitutionalAuthority",
        5 => "TransactionDiscovery",
        6 => "CorrelationGraph",
        7 => "GenesisRerun",
        8 => "CanonicalLedgerMerge",
        9 => "LedgerRemediation",
        10 => "PaymentRecovery",
        11 => "BankArtifactAutomation",
        12 => "ParityValidation",
        13 => "CorridorActivation",
        14 => "PermanentMonitoring",
        15 => "ControlHandover",
        16 => "FinalReport",
        17 => "GlobalBankDeployment",
        18 => "GlobalEntityMerge",
        19 => "GlobalOrchestration",
        _ => $"Section{section}"
    };
}
