using System.Globalization;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.RegularExpressions;
using Fabric.Data.Entities.Teams;
using KoreNet.Shared.Teams.DTOs;
using KoreNet.Shared.Teams.Interfaces;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;

namespace KoreNet.Teams.CardProgramGates;

/// <summary>
/// Mandatory human-approval gates for KoreOne production activation (spec §15–§18).
/// Discovery, reconciliation and readiness evaluation are automated; BIN
/// go-live and card activation each require their own durable, explicit
/// M365 approval by the accountable authority before the authorized
/// production route is invoked.
/// </summary>
public interface ICardProgramApprovalGateService
{
    Task<GateReadinessReport> EvaluateReadinessAsync(CardProgramGateKind kind, string programId,
        Guid correlationId, CancellationToken cancellationToken = default);

    Task<GateApprovalPanel> RequestApprovalAsync(CardProgramGateKind kind, string programId,
        Guid correlationId, CancellationToken cancellationToken = default);

    Task<GateApprovalPanel> RefreshDecisionAsync(CardProgramGateKind kind, string programId,
        Guid correlationId, CancellationToken cancellationToken = default);

    Task<GateApprovalPanel> GetPanelAsync(CardProgramGateKind kind, string programId,
        CancellationToken cancellationToken = default);

    Task<CardProgramApprovalDashboard> GetDashboardAsync(string programId,
        CancellationToken cancellationToken = default);

    Task<GateEvidenceView> GetEvidenceAsync(CardProgramGateKind kind, string programId,
        CancellationToken cancellationToken = default);

    Task<GateAuditView> GetAuditTrailAsync(CardProgramGateKind kind, string programId,
        CancellationToken cancellationToken = default);

    Task<GateExecutionResult> ExecuteAsync(CardProgramGateKind kind, string programId, string? actor,
        Guid correlationId, CancellationToken cancellationToken = default);

    Task<GateWorkflowAdvanceResult> AdvanceAsync(string programId, Guid correlationId,
        CancellationToken cancellationToken = default);
}

/// <summary>The gate is BLOCKED or otherwise cannot accept an approval request.</summary>
public sealed class CardProgramGateBlockedException(string message, IReadOnlyList<string> blockers)
    : InvalidOperationException(message)
{
    public IReadOnlyList<string> Blockers { get; } = blockers;
}

public sealed partial class CardProgramApprovalGateService(
    IM365ApprovalService approvals,
    ICardProgramGateStore store,
    ICardProgramEvidenceProvider evidence,
    IBinProductionDeploymentRoute deploymentRoute,
    ICardActivationProcessor activationProcessor,
    ICardLifecycleRegister lifecycleRegister,
    IOptions<CardProgramGateOptions> options,
    ILogger<CardProgramApprovalGateService> logger,
    TimeProvider? timeProvider = null) : ICardProgramApprovalGateService
{
    private const string Environment = "PRODUCTION";
    private const int ApprovalStatusPending = 0;
    private const int ApprovalStatusApproved = 1;
    private const int ApprovalStatusRejected = 2;
    private const int ApprovalStatusExpired = 3;
    private const int ApprovalStatusChangesRequested = 5;
    private const int DecisionApprove = 1;
    private const int MaxBatchIdLength = 36;
    private const string ConfigurationDriftReason = "CONFIGURATION_CHANGED_OUTSIDE_APPROVED_SCOPE";
    private static readonly TimeSpan InFlightWindow = TimeSpan.FromMinutes(10);

    private static readonly JsonSerializerOptions CanonicalJson = new() { WriteIndented = false };

    private readonly CardProgramGateOptions _options = options.Value;
    private readonly TimeProvider _clock = timeProvider ?? TimeProvider.System;

    private DateTime UtcNow => _clock.GetUtcNow().UtcDateTime;

    private sealed record Evaluation(
        GateReadinessReport Report,
        BinProductionConfiguration? Configuration,
        CardActivationBatchManifest? Manifest);

    // ── Readiness ──────────────────────────────────────────────────────────────

    public async Task<GateReadinessReport> EvaluateReadinessAsync(CardProgramGateKind kind, string programId,
        Guid correlationId, CancellationToken cancellationToken = default)
    {
        programId = NormalizeProgramId(programId);
        correlationId = EnsureCorrelation(correlationId);
        var gate = await store.GetOrCreateAsync(kind, programId, cancellationToken);
        var evaluation = await EvaluateAndPersistAsync(kind, gate, correlationId, cancellationToken);
        return evaluation.Report;
    }

    private async Task<Evaluation> EvaluateAndPersistAsync(CardProgramGateKind kind,
        TeamsCardProgramGateEntity gate, Guid correlationId, CancellationToken cancellationToken)
    {
        var previousStatus = gate.ReadinessStatus;
        var previousConfigurationSha = TryReadReport(gate.ReadinessReportJson)?.ConfigurationSha256;
        var evaluation = kind == CardProgramGateKind.BinGoLive
            ? await BuildBinEvaluationAsync(gate.ProgramId, correlationId, cancellationToken)
            : await BuildCardEvaluationAsync(gate.ProgramId, correlationId, cancellationToken);
        var report = evaluation.Report;

        gate.ReadinessStatus = report.Status;
        gate.ReadinessReportJson = JsonSerializer.Serialize(report, CanonicalJson);
        gate.ReadinessReportSha256 = report.ReportSha256;
        gate.EvaluatedAt = report.EvaluatedAtUtc;
        gate.LastCorrelationId = correlationId;
        await store.SaveAsync(gate, cancellationToken);

        if (previousStatus != report.Status
            || !string.Equals(previousConfigurationSha, report.ConfigurationSha256, StringComparison.OrdinalIgnoreCase))
        {
            await store.AuditAsync(
                report.IsReady ? kind.Trigger() : "CARD_PROGRAM_GATE_BLOCKED",
                correlationId, success: true, actor: _options.RequestingAgentId,
                new
                {
                    gateKind = report.GateKind, programId = report.ProgramId, status = report.Status,
                    reportId = report.ReportId, reportSha256 = report.ReportSha256,
                    configurationSha256 = report.ConfigurationSha256, blockers = report.Blockers,
                }, errorCode: null, cancellationToken);
        }

        await ApplyConfigurationDriftAsync(kind, gate, report, correlationId, cancellationToken);
        return evaluation;
    }

    private async Task<Evaluation> BuildBinEvaluationAsync(string programId, Guid correlationId,
        CancellationToken cancellationToken)
    {
        BinGoLiveEvidence bundle;
        try
        {
            bundle = await evidence.GetBinGoLiveEvidenceAsync(programId, cancellationToken);
        }
        catch (Exception error) when (error is not OperationCanceledException)
        {
            await ReportEvidenceFailureAsync(CardProgramGateKind.BinGoLive, programId, error, correlationId, cancellationToken);
            bundle = new BinGoLiveEvidence();
        }

        var requirements = EvaluateRequirements(GateRequirementCodes.BinEvidence, bundle.Requirements);
        var blockers = Blockers(requirements);
        var config = bundle.Configuration;
        string? configurationId = null, configSha = null, scopeSha = null;
        var scope = _options.BinApprovedChangeScope
            .Where(k => !string.IsNullOrWhiteSpace(k)).Select(k => k.Trim())
            .Distinct(StringComparer.Ordinal).OrderBy(k => k, StringComparer.Ordinal).ToArray();

        if (config is null)
        {
            blockers.Add("BIN_CONFIGURATION_MISSING");
        }
        else
        {
            blockers.AddRange(ValidateBinConfiguration(config, programId));
            if (!string.IsNullOrWhiteSpace(config.ConfigurationVersion) && config.ConfigurationVersion.Length <= 40)
                configurationId = $"{CardProgramGateKind.BinGoLive.ConfigurationIdPrefix()}{programId}:v{config.ConfigurationVersion.Trim()}";
            configSha = ComputeBinConfigurationSha(config, Array.Empty<string>());
            scopeSha = ComputeBinConfigurationSha(config, scope);
        }

        var report = Seal(new GateReadinessReport
        {
            ReportId = Guid.NewGuid(),
            GateKind = CardProgramGateNames.BinGoLive,
            Trigger = CardProgramGateNames.BinTrigger,
            ProgramId = programId,
            Status = blockers.Count == 0 ? GateReadinessStatuses.Ready : GateReadinessStatuses.Blocked,
            Requirements = requirements,
            Blockers = blockers,
            ConfigurationId = configurationId,
            BinReference = config?.BinReference,
            ConfigurationVersion = config?.ConfigurationVersion,
            ConfigurationSha256 = configSha,
            ApprovedChangeScope = scope,
            ScopeBindingSha256 = scopeSha,
            EvaluatedAtUtc = UtcNow,
            CorrelationId = correlationId,
        });
        return new Evaluation(report, config, null);
    }

    private async Task<Evaluation> BuildCardEvaluationAsync(string programId, Guid correlationId,
        CancellationToken cancellationToken)
    {
        CardActivationEvidence bundle;
        try
        {
            bundle = await evidence.GetCardActivationEvidenceAsync(programId, cancellationToken);
        }
        catch (Exception error) when (error is not OperationCanceledException)
        {
            await ReportEvidenceFailureAsync(CardProgramGateKind.CardActivation, programId, error, correlationId, cancellationToken);
            bundle = new CardActivationEvidence();
        }

        // Gate B is independent of the BIN approval, but requires the BIN
        // production deployment to be verified by an authoritative receipt.
        var binGate = await store.FindAsync(CardProgramGateKind.BinGoLive, programId, cancellationToken);
        var binVerified = binGate is not null
            && binGate.ProductionStatus == GateProductionStatuses.Live
            && binGate.ExecutionState == GateExecutionStates.Verified;
        var binReport = TryReadReport(binGate?.ReadinessReportJson);
        var binRequirement = new GateRequirementResult(
            GateRequirementCodes.BinProductionDeploymentVerified,
            "BIN production deployment verified",
            binVerified ? nameof(RequirementOutcome.Passed) : nameof(RequirementOutcome.Missing),
            binVerified ? binGate!.ApprovalReference : null,
            binVerified && binGate!.ExecutionReceiptJson is not null ? Sha256Hex(binGate.ExecutionReceiptJson) : null,
            binVerified ? "Authoritative production receipt verified" : "No verified BIN production deployment receipt",
            binVerified ? binGate!.ExecutionCompletedAt : null);

        var manifest = bundle.Manifest;
        var manifestErrors = ValidateManifest(manifest, programId, binVerified ? binReport?.BinReference : null);
        string? manifestSha = manifest is null ? null : ComputeManifestSha(manifest);
        var manifestRequirement = new GateRequirementResult(
            GateRequirementCodes.ActivationBatchManifest,
            "Activation batch manifest generated",
            manifestErrors.Count == 0 ? nameof(RequirementOutcome.Passed)
                : manifest is null ? nameof(RequirementOutcome.Missing) : nameof(RequirementOutcome.Failed),
            manifest?.BatchId,
            manifestSha,
            manifestErrors.Count == 0 ? null : string.Join("; ", manifestErrors),
            manifestErrors.Count == 0 ? UtcNow : null);

        var requirements = new List<GateRequirementResult> { binRequirement };
        requirements.AddRange(EvaluateRequirements(GateRequirementCodes.CardEvidence, bundle.Requirements));
        requirements.Add(manifestRequirement);
        var blockers = Blockers(requirements);

        CardBatchSummary? summary = null;
        string? configurationId = null;
        if (manifest is not null && manifestErrors.Count == 0)
        {
            summary = new CardBatchSummary(
                manifest.BatchId, manifest.BinReference,
                manifest.Cards.Count(c => c.Eligible), manifest.Cards.Count(c => !c.Eligible),
                manifest.FundingSourceReference, manifest.MaxAuthorizedExposure, manifest.ExposureCurrency);
            configurationId = $"{CardProgramGateKind.CardActivation.ConfigurationIdPrefix()}{programId}:{manifest.BatchId}";
        }

        var report = Seal(new GateReadinessReport
        {
            ReportId = Guid.NewGuid(),
            GateKind = CardProgramGateNames.CardActivation,
            Trigger = CardProgramGateNames.CardTrigger,
            ProgramId = programId,
            Status = blockers.Count == 0 ? GateReadinessStatuses.Ready : GateReadinessStatuses.Blocked,
            Requirements = requirements,
            Blockers = blockers,
            ConfigurationId = configurationId,
            BinReference = manifest?.BinReference,
            ConfigurationVersion = manifest?.BatchId,
            ConfigurationSha256 = manifestSha,
            ScopeBindingSha256 = manifestSha,
            CardBatch = summary,
            EvaluatedAtUtc = UtcNow,
            CorrelationId = correlationId,
        });
        return new Evaluation(report, null, manifest);
    }

    private static List<GateRequirementResult> EvaluateRequirements(
        IReadOnlyList<(string Code, string Title)> catalogue, IReadOnlyList<GateRequirementEvidence> supplied)
    {
        var results = new List<GateRequirementResult>(catalogue.Count);
        foreach (var (code, title) in catalogue)
        {
            var entries = supplied.Where(e => string.Equals(e.Code, code, StringComparison.Ordinal)).ToList();
            if (entries.Count == 0)
            {
                results.Add(new GateRequirementResult(code, title, nameof(RequirementOutcome.Missing),
                    null, null, "No evidence recorded in the register", null));
                continue;
            }
            if (entries.Count > 1)
            {
                // Conflicting register entries are reported, never resolved by picking one.
                results.Add(new GateRequirementResult(code, title, nameof(RequirementOutcome.Failed),
                    null, null, $"{entries.Count} conflicting evidence entries recorded", null));
                continue;
            }
            var entry = entries[0];
            if (entry.Outcome == RequirementOutcome.Passed
                && (string.IsNullOrWhiteSpace(entry.EvidenceReference) || !IsSha256(entry.EvidenceSha256)))
            {
                results.Add(new GateRequirementResult(code, title, nameof(RequirementOutcome.Failed),
                    entry.EvidenceReference, entry.EvidenceSha256,
                    "Passed outcome lacks an evidence reference or SHA-256 digest", entry.VerifiedAtUtc));
                continue;
            }
            results.Add(new GateRequirementResult(code, title, entry.Outcome.ToString(),
                entry.EvidenceReference, entry.EvidenceSha256?.ToLowerInvariant(), entry.Detail, entry.VerifiedAtUtc));
        }
        return results;
    }

    private static List<string> Blockers(IEnumerable<GateRequirementResult> requirements) =>
        requirements.Where(r => r.Outcome != nameof(RequirementOutcome.Passed))
            .Select(r => $"{r.Code}:{r.Outcome.ToUpperInvariant()}").ToList();

    private static IEnumerable<string> ValidateBinConfiguration(BinProductionConfiguration config, string programId)
    {
        if (!string.Equals(config.ProgramId?.Trim(), programId, StringComparison.Ordinal))
            yield return "BIN_CONFIGURATION_PROGRAM_MISMATCH";
        if (string.IsNullOrWhiteSpace(config.BinReference)) yield return "BIN_REFERENCE_MISSING";
        if (string.IsNullOrWhiteSpace(config.IssuerReference)) yield return "ISSUER_REFERENCE_MISSING";
        if (string.IsNullOrWhiteSpace(config.SchemeNetwork)) yield return "SCHEME_NETWORK_MISSING";
        if (string.IsNullOrWhiteSpace(config.ProcessorReference)) yield return "PROCESSOR_REFERENCE_MISSING";
        if (string.IsNullOrWhiteSpace(config.ConfigurationVersion) || config.ConfigurationVersion.Length > 40)
            yield return "CONFIGURATION_VERSION_INVALID";
    }

    private static List<string> ValidateManifest(CardActivationBatchManifest? manifest, string programId,
        string? verifiedBinReference)
    {
        var errors = new List<string>();
        if (manifest is null)
        {
            errors.Add("Activation batch manifest not generated");
            return errors;
        }
        if (string.IsNullOrWhiteSpace(manifest.BatchId) || manifest.BatchId.Length > MaxBatchIdLength
            || !SafeIdentifier().IsMatch(manifest.BatchId))
            errors.Add($"Batch id must be 1-{MaxBatchIdLength} characters [A-Za-z0-9._-]");
        if (!string.Equals(manifest.ProgramId?.Trim(), programId, StringComparison.Ordinal))
            errors.Add("Manifest program does not match the gate program");
        if (string.IsNullOrWhiteSpace(manifest.BinReference))
            errors.Add("Manifest BIN reference missing");
        else if (verifiedBinReference is not null
            && !string.Equals(manifest.BinReference, verifiedBinReference, StringComparison.Ordinal))
            errors.Add("Manifest BIN reference does not match the verified production BIN");
        if (string.IsNullOrWhiteSpace(manifest.FundingSourceReference))
            errors.Add("Funding source reference missing");
        if (!manifest.FundingSourceKoreOwned)
            errors.Add("Funding source is not Kore-owned (own-funds model)");
        if (manifest.MaxAuthorizedExposure <= 0m)
            errors.Add("Maximum authorized exposure must be positive");
        if (manifest.ExposureCurrency is null || !CurrencyCode().IsMatch(manifest.ExposureCurrency))
            errors.Add("Exposure currency must be an ISO-4217 code");
        if (!manifest.Cards.Any(c => c.Eligible))
            errors.Add("Batch contains no eligible cards");
        var duplicates = manifest.Cards.GroupBy(c => c.CardReference, StringComparer.Ordinal)
            .Where(g => g.Count() > 1).Select(g => g.Key).ToList();
        if (duplicates.Count > 0)
            errors.Add($"Duplicate card references: {duplicates.Count}");
        foreach (var card in manifest.Cards)
        {
            if (string.IsNullOrWhiteSpace(card.CardReference) || card.CardReference.Length > 128)
            {
                errors.Add("Card reference missing or too long");
                break;
            }
            if (LooksLikePan(card.CardReference) || LooksLikePan(card.CardholderReference))
            {
                errors.Add("Manifest contains a value resembling a PAN — only tokenised references are permitted");
                break;
            }
        }
        return errors;
    }

    /// <summary>A digits-only value of PAN length is treated as a PAN and rejected.</summary>
    internal static bool LooksLikePan(string? value)
    {
        if (string.IsNullOrEmpty(value)) return false;
        var digits = new StringBuilder(value.Length);
        foreach (var ch in value)
        {
            if (char.IsDigit(ch)) digits.Append(ch);
            else if (ch is ' ' or '-') continue;
            else return false;
        }
        return digits.Length is >= 13 and <= 19;
    }

    // ── Approval request / refresh ───────────────────────────────────────────

    public async Task<GateApprovalPanel> RequestApprovalAsync(CardProgramGateKind kind, string programId,
        Guid correlationId, CancellationToken cancellationToken = default)
    {
        programId = NormalizeProgramId(programId);
        correlationId = EnsureCorrelation(correlationId);
        var approver = RequireApproverConfiguration();
        var gate = await store.GetOrCreateAsync(kind, programId, cancellationToken);
        var evaluation = await EvaluateAndPersistAsync(kind, gate, correlationId, cancellationToken);
        await SyncDecisionAsync(gate, correlationId, cancellationToken);

        if (gate.ExecutionState == GateExecutionStates.Verified)
            throw new CardProgramGateBlockedException(
                $"{kind.PanelTitle()} has already been executed and verified", new[] { "ALREADY_EXECUTED" });
        if (!GateApprovalStates.AllowsNewRequest(gate.ApprovalState))
            return await BuildPanelAsync(kind, gate, cancellationToken);

        var report = evaluation.Report;
        if (!report.IsReady || report.ConfigurationId is null || report.ConfigurationSha256 is null)
        {
            await store.AuditAsync("CARD_PROGRAM_APPROVAL_REQUEST_REFUSED", correlationId, success: false,
                _options.RequestingAgentId,
                new { gateKind = report.GateKind, programId, status = report.Status, blockers = report.Blockers },
                "GATE_BLOCKED", cancellationToken);
            throw new CardProgramGateBlockedException(
                $"{kind.PanelTitle()} is BLOCKED — approval cannot be requested", report.Blockers);
        }

        gate.AttemptNumber++;
        var spec = BuildApprovalSpec(kind, gate, report, approver, correlationId);
        await store.SaveAsync(gate, cancellationToken);
        var request = await approvals.CreateAsync(spec, cancellationToken);

        gate.ApprovalRequestId = request.Id;
        gate.ApprovalReference = request.Reference;
        gate.BoundConfigurationId = report.ConfigurationId;
        gate.BoundConfigurationSha256 = report.ConfigurationSha256;
        gate.BoundScopeSha256 = report.ScopeBindingSha256;
        gate.ApprovedChangeScopeJson = JsonSerializer.Serialize(report.ApprovedChangeScope, CanonicalJson);
        gate.BoundReadinessReportSha256 = report.ReportSha256;
        gate.ApprovalState = MapApprovalState(request);
        gate.ApprovalStateReason = null;
        gate.ApprovalRequestedAt = request.CreatedAt;
        gate.ApprovalExpiresAt = request.ExpiresAt;
        if (gate.ExecutionState == GateExecutionStates.Failed)
            gate.ExecutionState = GateExecutionStates.NotExecuted;
        gate.LastCorrelationId = correlationId;
        await store.SaveAsync(gate, cancellationToken);

        await store.AuditAsync("CARD_PROGRAM_APPROVAL_REQUESTED", correlationId, success: true,
            _options.RequestingAgentId,
            new
            {
                gateKind = report.GateKind, programId, approvalReference = request.Reference,
                configurationId = report.ConfigurationId, configurationSha256 = report.ConfigurationSha256,
                readinessReportSha256 = report.ReportSha256, expiresAtUtc = request.ExpiresAt,
                delivered = request.Deliveries.Any(d => d.Delivered),
            }, null, cancellationToken);
        logger.LogInformation(
            "Card program approval requested; gate={Gate} program={ProgramId} reference={Reference} correlationId={CorrelationId}",
            report.GateKind, programId, request.Reference, correlationId);

        return await BuildPanelAsync(kind, gate, cancellationToken);
    }

    private M365ApprovalRequestSpec BuildApprovalSpec(CardProgramGateKind kind, TeamsCardProgramGateEntity gate,
        GateReadinessReport report, string approverAadId, Guid correlationId)
    {
        var validity = kind == CardProgramGateKind.BinGoLive
            ? _options.BinApprovalValidityMinutes : _options.CardApprovalValidityMinutes;
        var passed = report.Requirements.Count(r => r.Outcome == nameof(RequirementOutcome.Passed));
        var details = new StringBuilder()
            .AppendLine($"Gate: {kind.PanelTitle()} (trigger {report.Trigger})")
            .AppendLine($"Card program: {report.ProgramId}")
            .AppendLine($"BIN reference: {report.BinReference}")
            .AppendLine($"Configuration: {report.ConfigurationId}")
            .AppendLine($"Configuration SHA-256: {report.ConfigurationSha256}")
            .AppendLine($"Readiness report: {report.ReportId} (SHA-256 {report.ReportSha256})")
            .AppendLine($"Evidence: {passed} of {report.Requirements.Count} mandatory requirements passed");
        if (kind == CardProgramGateKind.BinGoLive)
        {
            details.AppendLine(report.ApprovedChangeScope.Count == 0
                ? "Approved change scope: none — any configuration change invalidates this approval"
                : $"Approved change scope: {string.Join(", ", report.ApprovedChangeScope)}");
        }
        else if (report.CardBatch is { } batch)
        {
            details.AppendLine($"Activation batch: {batch.BatchId}")
                .AppendLine($"Eligible cards: {batch.EligibleCards}")
                .AppendLine($"Funding source (Kore-owned): {batch.FundingSourceReference}")
                .AppendLine($"Maximum authorized exposure: {batch.MaxAuthorizedExposure.ToString(CultureInfo.InvariantCulture)} {batch.ExposureCurrency}")
                .AppendLine("Any change to the batch invalidates this approval.");
        }
        details.AppendLine($"Authorized approver: {_options.AuthorizedApproverDisplayName}")
            .AppendLine($"Approval validity: {validity} minutes")
            .Append("On APPROVE, execution runs only through the authorized production route and is recorded against this reference.");

        var shaPrefix = report.ConfigurationSha256![..16];
        return new M365ApprovalRequestSpec
        {
            Title = kind == CardProgramGateKind.BinGoLive
                ? $"KoreOne BIN production go-live — {report.ProgramId}"
                : $"KoreOne card activation — {report.ProgramId} batch {report.CardBatch?.BatchId}",
            Details = details.ToString(),
            ConfigurationId = report.ConfigurationId!,
            ConfigurationSha256 = report.ConfigurationSha256,
            Environment = Environment,
            ApprovalType = M365ApprovalTypes.Single,
            FourEyesRequired = false,
            RequestingAgentId = _options.RequestingAgentId,
            RequestingAgentName = _options.RequestingAgentName,
            RequestedByAadId = _options.RequestedByAadId,
            RequestedByDisplayName = _options.RequestedByDisplayName,
            DedupKey = $"{kind.ToWire()}:{report.ProgramId}:{gate.AttemptNumber}:{shaPrefix}",
            CorrelationId = correlationId,
            ExpiresInMinutes = validity,
            Stages =
            {
                new M365ApprovalStageSpec
                {
                    Name = "Accountable authority",
                    Mode = "all",
                    Approvers =
                    {
                        new M365ApproverRef
                        {
                            AadId = approverAadId,
                            DisplayName = _options.AuthorizedApproverDisplayName,
                            Role = "Accountable Authority",
                        },
                    },
                },
            },
        };
    }

    public async Task<GateApprovalPanel> RefreshDecisionAsync(CardProgramGateKind kind, string programId,
        Guid correlationId, CancellationToken cancellationToken = default)
    {
        programId = NormalizeProgramId(programId);
        correlationId = EnsureCorrelation(correlationId);
        var gate = await store.GetOrCreateAsync(kind, programId, cancellationToken);
        await EvaluateAndPersistAsync(kind, gate, correlationId, cancellationToken);
        await SyncDecisionAsync(gate, correlationId, cancellationToken);
        return await BuildPanelAsync(kind, gate, cancellationToken);
    }

    /// <summary>Pulls the authoritative decision from the M365 approval engine into the gate row.</summary>
    private async Task<M365ApprovalRequestDto?> SyncDecisionAsync(TeamsCardProgramGateEntity gate,
        Guid correlationId, CancellationToken cancellationToken)
    {
        if (gate.ApprovalReference is null)
        {
            gate.ApprovalState = GateApprovalStates.NotRequested;
            return null;
        }

        var request = await approvals.GetAsync(gate.ApprovalReference, cancellationToken);
        var previous = gate.ApprovalState;
        if (request is null)
        {
            gate.ApprovalState = GateApprovalStates.Cancelled;
            gate.ApprovalStateReason = "APPROVAL_RECORD_NOT_FOUND";
        }
        else if (gate.ApprovalState == GateApprovalStates.Cancelled
                 && gate.ApprovalStateReason == ConfigurationDriftReason)
        {
            // Invalidated by the gate; a later M365 status can never revive it.
        }
        else
        {
            gate.ApprovalState = MapApprovalState(request);
            gate.ApprovalStateReason = request.FinalStatusReason;
            gate.ApprovalExpiresAt = request.ExpiresAt;
        }

        if (previous != gate.ApprovalState)
        {
            gate.LastCorrelationId = correlationId;
            await store.SaveAsync(gate, cancellationToken);
            await store.AuditAsync("CARD_PROGRAM_APPROVAL_STATE_CHANGED", correlationId, success: true,
                _options.RequestingAgentId,
                new
                {
                    gateKind = gate.GateKind, programId = gate.ProgramId,
                    approvalReference = gate.ApprovalReference, from = previous, to = gate.ApprovalState,
                    reason = gate.ApprovalStateReason,
                }, null, cancellationToken);
        }
        return request;
    }

    private string MapApprovalState(M365ApprovalRequestDto request)
    {
        var expired = request.ExpiresAt is null || request.ExpiresAt <= UtcNow;
        return request.Status switch
        {
            ApprovalStatusPending => expired ? GateApprovalStates.Expired : GateApprovalStates.PendingApproval,
            ApprovalStatusApproved => expired ? GateApprovalStates.Expired : GateApprovalStates.Approved,
            ApprovalStatusRejected or ApprovalStatusChangesRequested => GateApprovalStates.Rejected,
            ApprovalStatusExpired => GateApprovalStates.Expired,
            _ => GateApprovalStates.Cancelled,
        };
    }

    /// <summary>
    /// Configuration changes outside the approved scope invalidate an open or
    /// granted approval (spec §16). Pending requests are cancelled in the M365
    /// engine; granted approvals are invalidated at the gate (the engine keeps
    /// the historical decision immutable).
    /// </summary>
    private async Task ApplyConfigurationDriftAsync(CardProgramGateKind kind, TeamsCardProgramGateEntity gate,
        GateReadinessReport report, Guid correlationId, CancellationToken cancellationToken)
    {
        if (gate.ApprovalReference is not null)
            await SyncDecisionAsync(gate, correlationId, cancellationToken);
        if (gate.ApprovalState is not (GateApprovalStates.PendingApproval or GateApprovalStates.Approved)
            || gate.ExecutionState == GateExecutionStates.Verified
            || gate.BoundConfigurationSha256 is null
            || report.ConfigurationSha256 is null)
            return;
        if (WithinApprovedScope(kind, gate, report))
            return;

        var wasPending = gate.ApprovalState == GateApprovalStates.PendingApproval;
        if (wasPending && gate.ApprovalReference is not null)
        {
            try
            {
                await approvals.CancelAsync(gate.ApprovalReference, _options.RequestingAgentId,
                    "Configuration changed outside the approved scope", cancellationToken);
            }
            catch (InvalidOperationException error)
            {
                logger.LogWarning(
                    "Approval cancel after configuration drift was not applied; reference={Reference} reason={Reason} correlationId={CorrelationId}",
                    gate.ApprovalReference, error.Message, correlationId);
            }
        }
        gate.ApprovalState = GateApprovalStates.Cancelled;
        gate.ApprovalStateReason = ConfigurationDriftReason;
        gate.LastCorrelationId = correlationId;
        await store.SaveAsync(gate, cancellationToken);
        await store.AuditAsync("CARD_PROGRAM_APPROVAL_INVALIDATED", correlationId, success: false,
            _options.RequestingAgentId,
            new
            {
                gateKind = gate.GateKind, programId = gate.ProgramId, approvalReference = gate.ApprovalReference,
                boundConfigurationSha256 = gate.BoundConfigurationSha256,
                currentConfigurationSha256 = report.ConfigurationSha256, wasPending,
            }, ConfigurationDriftReason, cancellationToken);
    }

    private static bool WithinApprovedScope(CardProgramGateKind kind, TeamsCardProgramGateEntity gate,
        GateReadinessReport report)
    {
        if (string.Equals(gate.BoundConfigurationSha256, report.ConfigurationSha256, StringComparison.OrdinalIgnoreCase))
            return true;
        if (kind != CardProgramGateKind.BinGoLive || gate.BoundScopeSha256 is null || report.ScopeBindingSha256 is null)
            return false;
        var boundScope = gate.ApprovedChangeScopeJson is null
            ? Array.Empty<string>()
            : JsonSerializer.Deserialize<string[]>(gate.ApprovedChangeScopeJson) ?? Array.Empty<string>();
        if (boundScope.Length == 0 || !boundScope.SequenceEqual(report.ApprovedChangeScope, StringComparer.Ordinal))
            return false;
        return string.Equals(gate.BoundScopeSha256, report.ScopeBindingSha256, StringComparison.OrdinalIgnoreCase);
    }

    // ── Approval verification ─────────────────────────────────────────────────

    private async Task<(List<string> Blockers, M365ApprovalRequestDto? Request, bool? ChainValid)> VerifyApprovalAsync(
        CardProgramGateKind kind, TeamsCardProgramGateEntity gate, GateReadinessReport? report,
        CancellationToken cancellationToken)
    {
        var blockers = new List<string>();
        if (gate.ApprovalReference is null || gate.ApprovalRequestId is null)
        {
            blockers.Add("NO_APPROVAL_REQUESTED");
            return (blockers, null, null);
        }

        var request = await approvals.GetAsync(gate.ApprovalReference, cancellationToken);
        if (request is null)
        {
            blockers.Add("APPROVAL_NOT_FOUND");
            return (blockers, null, null);
        }

        if (request.Id != gate.ApprovalRequestId
            || !string.Equals(request.ConfigurationId, gate.BoundConfigurationId, StringComparison.Ordinal)
            || !request.ConfigurationId.StartsWith(kind.ConfigurationIdPrefix(), StringComparison.Ordinal))
            blockers.Add("APPROVAL_GATE_MISMATCH");
        if (!string.Equals(request.Environment, Environment, StringComparison.OrdinalIgnoreCase))
            blockers.Add("APPROVAL_ENVIRONMENT_MISMATCH");
        if (!string.Equals(request.ConfigurationSha256, gate.BoundConfigurationSha256, StringComparison.OrdinalIgnoreCase))
            blockers.Add("APPROVAL_CONFIGURATION_BINDING_MISMATCH");

        if (gate.ApprovalState == GateApprovalStates.Cancelled && gate.ApprovalStateReason == ConfigurationDriftReason)
            blockers.Add(ConfigurationDriftReason);
        else
        {
            var state = MapApprovalState(request);
            if (state != GateApprovalStates.Approved)
                blockers.Add($"APPROVAL_{state}");
        }

        var approver = _options.AuthorizedApproverAadId?.Trim() ?? string.Empty;
        var approvedByAuthority = request.Status == ApprovalStatusApproved && request.Stages.Count > 0
            && request.Stages.SelectMany(s => s.Decisions).Any(d => d.Decision == DecisionApprove
                && (string.Equals(d.ActorAadId, approver, StringComparison.OrdinalIgnoreCase)
                    || string.Equals(d.DelegatedForAadId, approver, StringComparison.OrdinalIgnoreCase)));
        if (request.Status == ApprovalStatusApproved && !approvedByAuthority)
            blockers.Add("APPROVER_NOT_AUTHORIZED");

        bool? chainValid = null;
        try
        {
            chainValid = await approvals.VerifyAuditChainAsync(gate.ApprovalReference, cancellationToken);
        }
        catch (InvalidOperationException)
        {
            chainValid = false;
        }
        if (chainValid != true)
            blockers.Add("APPROVAL_AUDIT_CHAIN_INVALID");

        if (report is null)
            blockers.Add("READINESS_NOT_EVALUATED");
        else
        {
            if (!report.IsReady)
                blockers.Add("READINESS_BLOCKED");
            if (report.ConfigurationSha256 is null || !WithinApprovedScope(kind, gate, report))
                blockers.Add(kind == CardProgramGateKind.CardActivation
                    ? "ACTIVATION_BATCH_CHANGED"
                    : ConfigurationDriftReason);
        }

        return (blockers.Distinct(StringComparer.Ordinal).ToList(), request, chainValid);
    }

    // ── Execution ─────────────────────────────────────────────────────────────

    public async Task<GateExecutionResult> ExecuteAsync(CardProgramGateKind kind, string programId, string? actor,
        Guid correlationId, CancellationToken cancellationToken = default)
    {
        programId = NormalizeProgramId(programId);
        correlationId = EnsureCorrelation(correlationId);
        RequireApproverConfiguration();
        var gate = await store.GetOrCreateAsync(kind, programId, cancellationToken);
        return kind == CardProgramGateKind.BinGoLive
            ? await ExecuteBinGoLiveAsync(gate, actor, correlationId, cancellationToken)
            : await ExecuteCardActivationAsync(gate, actor, correlationId, cancellationToken);
    }

    private async Task<GateExecutionResult> ExecuteBinGoLiveAsync(TeamsCardProgramGateEntity gate, string? actor,
        Guid correlationId, CancellationToken cancellationToken)
    {
        const CardProgramGateKind kind = CardProgramGateKind.BinGoLive;
        var priorReceipt = Deserialize<ProductionExecutionReceipt>(gate.ExecutionReceiptJson);
        if (gate.ExecutionState == GateExecutionStates.Verified && gate.ProductionStatus == GateProductionStatuses.Live)
            return BinResult(gate, executed: false, refused: false, Array.Empty<string>(), priorReceipt, correlationId);

        var evaluation = await EvaluateAndPersistAsync(kind, gate, correlationId, cancellationToken);
        var (blockers, _, _) = await VerifyApprovalAsync(kind, gate, evaluation.Report, cancellationToken);

        // Reconcile an instruction already sent. This is bound to the claim-time key, approval and
        // configuration, and needs no still-valid approval because nothing new is sent.
        if (gate.ExecutionState is GateExecutionStates.Executing or GateExecutionStates.ExecutedUnverified
            && gate.ExecutionIdempotencyKey is not null)
        {
            if (IsFreshlyInFlight(gate))
                return await RefuseAsync(kind, gate, actor, new[] { "EXECUTION_IN_PROGRESS" }, correlationId, cancellationToken);
            var key = gate.ExecutionIdempotencyKey;
            var receipt = priorReceipt is not null && string.Equals(priorReceipt.IdempotencyKey, key, StringComparison.Ordinal)
                ? priorReceipt : null;
            if (receipt is null)
            {
                try
                {
                    receipt = await deploymentRoute.FindReceiptAsync(key, cancellationToken);
                }
                catch (Exception error) when (error is not OperationCanceledException)
                {
                    return await RouteFaultAsync(kind, gate, actor, "ROUTE_RECEIPT_LOOKUP_FAILED", error,
                        keepState: true, correlationId, cancellationToken);
                }
            }
            if (receipt is not null)
                return await CompleteBinAsync(gate, actor, receipt, correlationId, cancellationToken);
            // The route has no record of the instruction: treat it as never sent and fall through to a
            // new send, which requires a currently valid approval.
        }

        if (blockers.Count > 0)
            return await RefuseAsync(kind, gate, actor, blockers, correlationId, cancellationToken);

        var report = evaluation.Report;
        gate.ExecutionApprovalReference = gate.ApprovalReference;
        gate.ExecutionConfigurationSha256 = report.ConfigurationSha256;
        gate.ExecutionIdempotencyKey = $"bin-golive:{gate.ProgramId}:{gate.ApprovalReference}:{report.ConfigurationSha256}";
        if (!await TryClaimExecutionAsync(gate, correlationId, cancellationToken))
            return await RefuseAsync(kind, gate, actor, new[] { "EXECUTION_ALREADY_CLAIMED" }, correlationId, cancellationToken);
        await store.AuditAsync("BIN_GO_LIVE_EXECUTION_STARTED", correlationId, success: true, actor,
            new
            {
                programId = gate.ProgramId, approvalReference = gate.ExecutionApprovalReference,
                idempotencyKey = gate.ExecutionIdempotencyKey, configurationSha256 = gate.ExecutionConfigurationSha256,
            }, null, cancellationToken);

        ProductionExecutionReceipt sent;
        try
        {
            sent = await deploymentRoute.ExecuteGoLiveAsync(new BinGoLiveExecutionRequest(
                gate.ProgramId, evaluation.Configuration!.BinReference, report.ConfigurationId!,
                gate.ExecutionConfigurationSha256!, gate.ExecutionApprovalReference!, gate.ExecutionIdempotencyKey,
                correlationId), cancellationToken);
        }
        catch (CardProgramRouteUnavailableException error)
        {
            return await RouteFaultAsync(kind, gate, actor, "ROUTE_UNAVAILABLE", error,
                keepState: false, correlationId, cancellationToken);
        }
        catch (Exception error) when (error is not OperationCanceledException)
        {
            // Outcome unknown — the next attempt reconciles by the bound idempotency key, never blindly re-sends.
            return await RouteFaultAsync(kind, gate, actor, "ROUTE_OUTCOME_UNKNOWN", error,
                keepState: true, correlationId, cancellationToken);
        }
        return await CompleteBinAsync(gate, actor, sent, correlationId, cancellationToken);
    }

    /// <summary>Records the route receipt and changes production status only after authoritative verification.</summary>
    private async Task<GateExecutionResult> CompleteBinAsync(TeamsCardProgramGateEntity gate, string? actor,
        ProductionExecutionReceipt receipt, Guid correlationId, CancellationToken cancellationToken)
    {
        if (!receipt.Accepted)
        {
            gate.ExecutionReceiptJson = JsonSerializer.Serialize(receipt, CanonicalJson);
            gate.ExecutionState = GateExecutionStates.Failed;
            gate.ExecutionCompletedAt = UtcNow;
            await store.SaveAsync(gate, cancellationToken);
            await store.AuditAsync("BIN_GO_LIVE_EXECUTION_REJECTED", correlationId, success: false, actor,
                new { programId = gate.ProgramId, receiptId = receipt.ReceiptId, detail = receipt.Detail },
                "ROUTE_REJECTED", cancellationToken);
            return BinResult(gate, executed: true, refused: false, new[] { "ROUTE_REJECTED" }, receipt, correlationId);
        }

        var verification = await VerifyBinReceiptAsync(receipt, gate.ExecutionIdempotencyKey!,
            gate.ExecutionApprovalReference!, gate.ExecutionConfigurationSha256!, correlationId, cancellationToken);
        receipt = WithVerification(receipt, verification);
        gate.ExecutionReceiptJson = JsonSerializer.Serialize(receipt, CanonicalJson);
        if (verification.Verified)
        {
            gate.ExecutionState = GateExecutionStates.Verified;
            gate.ProductionStatus = GateProductionStatuses.Live;
            gate.ExecutionCompletedAt = UtcNow;
        }
        else
        {
            gate.ExecutionState = GateExecutionStates.ExecutedUnverified;
        }
        gate.LastCorrelationId = correlationId;
        await store.SaveAsync(gate, cancellationToken);
        await store.AuditAsync(
            verification.Verified ? "BIN_GO_LIVE_PRODUCTION_VERIFIED" : "BIN_GO_LIVE_RECEIPT_UNVERIFIED",
            correlationId, verification.Verified, actor,
            new
            {
                programId = gate.ProgramId, approvalReference = gate.ExecutionApprovalReference,
                receiptId = receipt.ReceiptId, route = receipt.Route, verification = verification.Detail,
                productionStatus = gate.ProductionStatus,
            }, verification.Verified ? null : "RECEIPT_UNVERIFIED", cancellationToken);
        return BinResult(gate, executed: true, refused: false,
            verification.Verified ? Array.Empty<string>() : new[] { "RECEIPT_UNVERIFIED" }, receipt, correlationId);
    }

    private async Task<ReceiptVerification> VerifyBinReceiptAsync(ProductionExecutionReceipt receipt,
        string idempotencyKey, string approvalReference, string configurationSha256, Guid correlationId,
        CancellationToken cancellationToken)
    {
        if (!string.Equals(receipt.IdempotencyKey, idempotencyKey, StringComparison.Ordinal)
            || !string.Equals(receipt.ApprovalReference, approvalReference, StringComparison.Ordinal)
            || !string.Equals(receipt.ConfigurationSha256, configurationSha256, StringComparison.OrdinalIgnoreCase)
            || string.IsNullOrWhiteSpace(receipt.ReceiptId))
            return new ReceiptVerification(false, "RECEIPT_BINDING_MISMATCH");
        try
        {
            return await deploymentRoute.VerifyReceiptAsync(receipt, correlationId, cancellationToken);
        }
        catch (Exception error) when (error is not OperationCanceledException)
        {
            logger.LogError("BIN receipt verification failed; errorType={ErrorType} correlationId={CorrelationId}",
                error.GetType().Name, correlationId);
            return new ReceiptVerification(false, "RECEIPT_VERIFICATION_FAILED");
        }
    }

    private async Task<GateExecutionResult> ExecuteCardActivationAsync(TeamsCardProgramGateEntity gate, string? actor,
        Guid correlationId, CancellationToken cancellationToken)
    {
        const CardProgramGateKind kind = CardProgramGateKind.CardActivation;
        if (gate.ExecutionState == GateExecutionStates.Verified && gate.ProductionStatus == GateProductionStatuses.Activated)
            return CardResult(gate, executed: false, refused: false, Array.Empty<string>(), ReadOutcomes(gate), correlationId);

        var evaluation = await EvaluateAndPersistAsync(kind, gate, correlationId, cancellationToken);
        var (blockers, _, _) = await VerifyApprovalAsync(kind, gate, evaluation.Report, cancellationToken);
        var binGate = await store.FindAsync(CardProgramGateKind.BinGoLive, gate.ProgramId, cancellationToken);
        if (binGate is null || binGate.ProductionStatus != GateProductionStatuses.Live
            || binGate.ExecutionState != GateExecutionStates.Verified)
            blockers.Add("BIN_PRODUCTION_NOT_VERIFIED");
        blockers = blockers.Distinct(StringComparer.Ordinal).ToList();
        if (IsFreshlyInFlight(gate))
            return await RefuseAsync(kind, gate, actor, new[] { "EXECUTION_IN_PROGRESS" }, correlationId, cancellationToken);

        var allOutcomes = ReadOutcomes(gate);
        if (blockers.Count > 0)
        {
            // Activations already sent are reconciled (lookup + verify only); nothing new is sent.
            var pending = allOutcomes.Where(NeedsReconciliation).ToList();
            if (pending.Count == 0)
                return await RefuseAsync(kind, gate, actor, blockers, correlationId, cancellationToken);
            foreach (var prior in pending)
            {
                var reconciled = await ReconcileCardAsync(gate, prior, correlationId, cancellationToken);
                allOutcomes[allOutcomes.IndexOf(prior)] = reconciled;
                gate.ExecutionReceiptJson = JsonSerializer.Serialize(allOutcomes, CanonicalJson);
                await store.SaveAsync(gate, cancellationToken);
            }
            var batchOfPending = pending[0].IdempotencyKey.Split(':')[0];
            await FinalizeCardRunAsync(gate, actor, batchOfPending, allOutcomes, routeUnavailable: false,
                correlationId, cancellationToken);
            return CardResult(gate, executed: false, refused: true, blockers.Append("RECONCILED_ONLY").ToList(),
                allOutcomes, correlationId);
        }

        var manifest = evaluation.Manifest!;
        var batchPrefix = manifest.BatchId + ":";
        var otherBatches = allOutcomes
            .Where(o => !o.IdempotencyKey.StartsWith(batchPrefix, StringComparison.Ordinal)).ToList();
        var outcomes = allOutcomes
            .Where(o => o.IdempotencyKey.StartsWith(batchPrefix, StringComparison.Ordinal))
            .ToDictionary(o => o.CardReference, StringComparer.Ordinal);
        List<CardActivationOutcome> Combined() => otherBatches.Concat(outcomes.Values).ToList();

        gate.ExecutionApprovalReference = gate.ApprovalReference;
        gate.ExecutionConfigurationSha256 = evaluation.Report.ConfigurationSha256;
        gate.ExecutionIdempotencyKey = manifest.BatchId;
        if (!await TryClaimExecutionAsync(gate, correlationId, cancellationToken))
            return await RefuseAsync(kind, gate, actor, new[] { "EXECUTION_ALREADY_CLAIMED" }, correlationId, cancellationToken);
        await store.AuditAsync("CARD_ACTIVATION_EXECUTION_STARTED", correlationId, success: true, actor,
            new
            {
                programId = gate.ProgramId, batchId = manifest.BatchId, approvalReference = gate.ApprovalReference,
                eligibleCards = manifest.Cards.Count(c => c.Eligible),
            }, null, cancellationToken);

        var routeUnavailable = false;
        foreach (var card in manifest.Cards.OrderBy(c => c.CardReference, StringComparer.Ordinal))
        {
            var idempotencyKey = $"{manifest.BatchId}:{card.CardReference}";
            outcomes.TryGetValue(card.CardReference, out var prior);
            if (!card.Eligible)
            {
                outcomes[card.CardReference] = Outcome(card.CardReference, idempotencyKey,
                    CardActivationOutcomeStatuses.NotEligible, null, null, card.IneligibilityReason, null);
                continue;
            }
            if (prior?.Status == CardActivationOutcomeStatuses.Activated)
                continue;

            var outcome = NeedsReconciliation(prior)
                ? await ReconcileCardAsync(gate, prior!, correlationId, cancellationToken)
                : null;
            if (outcome is null || outcome.Status == CardActivationOutcomeStatuses.OutcomeUnknown
                && outcome.FailureCode == "ROUTE_NO_RECORD")
                outcome = await ActivateOneAsync(gate, manifest, card, idempotencyKey, correlationId, cancellationToken);
            routeUnavailable |= outcome.FailureCode == "ROUTE_UNAVAILABLE";
            outcomes[card.CardReference] = outcome;
            gate.ExecutionReceiptJson = JsonSerializer.Serialize(Combined(), CanonicalJson);
            await store.SaveAsync(gate, cancellationToken);
        }

        var combined = Combined();
        await FinalizeCardRunAsync(gate, actor, manifest.BatchId, combined, routeUnavailable, correlationId, cancellationToken);
        var resultBlockers = gate.ExecutionState == GateExecutionStates.Verified
            ? Array.Empty<string>() : new[] { gate.ExecutionState };
        return CardResult(gate, executed: true, refused: false, resultBlockers, combined, correlationId);
    }

    private static bool NeedsReconciliation(CardActivationOutcome? outcome)
        => outcome?.Status is CardActivationOutcomeStatuses.OutcomeUnknown or CardActivationOutcomeStatuses.Unverified;

    private async Task FinalizeCardRunAsync(TeamsCardProgramGateEntity gate, string? actor, string batchId,
        List<CardActivationOutcome> allOutcomes, bool routeUnavailable, Guid correlationId,
        CancellationToken cancellationToken)
    {
        var batch = allOutcomes.Where(o => o.IdempotencyKey.StartsWith(batchId + ":", StringComparison.Ordinal)).ToList();
        var eligible = batch.Count(o => o.Status != CardActivationOutcomeStatuses.NotEligible);
        var activated = batch.Count(o => o.Status == CardActivationOutcomeStatuses.Activated);
        gate.ProductionStatus = eligible > 0 && activated == eligible ? GateProductionStatuses.Activated
            : activated > 0 ? GateProductionStatuses.PartiallyActivated : GateProductionStatuses.NotActivated;
        gate.ExecutionState = eligible > 0 && activated == eligible ? GateExecutionStates.Verified
            : activated == 0 && routeUnavailable ? GateExecutionStates.Failed
            : GateExecutionStates.CompletedWithExceptions;
        gate.ExecutionCompletedAt = UtcNow;
        gate.LastCorrelationId = correlationId;
        gate.ExecutionReceiptJson = JsonSerializer.Serialize(allOutcomes, CanonicalJson);
        await store.SaveAsync(gate, cancellationToken);

        var exceptions = batch.Where(o => o.Status != CardActivationOutcomeStatuses.Activated)
            .Select(o => new { o.CardReference, o.Status, o.FailureCode, o.Detail }).ToList();
        await store.AuditAsync("CARD_ACTIVATION_COMPLETION_REPORT", correlationId, success: true, actor,
            new
            {
                programId = gate.ProgramId, batchId, approvalReference = gate.ExecutionApprovalReference,
                eligibleCards = eligible, activatedCards = activated, exceptionCount = exceptions.Count,
                productionStatus = gate.ProductionStatus,
            }, null, cancellationToken);
        if (exceptions.Count > 0)
        {
            await store.AuditAsync("CARD_ACTIVATION_EXCEPTION_REPORT", correlationId, success: false, actor,
                new { programId = gate.ProgramId, batchId, exceptions },
                routeUnavailable ? "ROUTE_UNAVAILABLE" : "CARD_ACTIVATION_EXCEPTIONS", cancellationToken);
        }
    }

    /// <summary>Looks up and verifies a previously sent activation; never sends a new instruction.</summary>
    private async Task<CardActivationOutcome> ReconcileCardAsync(TeamsCardProgramGateEntity gate,
        CardActivationOutcome prior, Guid correlationId, CancellationToken cancellationToken)
    {
        var approvalReference = prior.ApprovalReference ?? gate.ExecutionApprovalReference ?? gate.ApprovalReference!;
        CardActivationReceipt? receipt;
        try
        {
            receipt = await activationProcessor.FindReceiptAsync(prior.IdempotencyKey, cancellationToken);
        }
        catch (Exception error) when (error is not OperationCanceledException)
        {
            return Outcome(prior.CardReference, prior.IdempotencyKey, CardActivationOutcomeStatuses.OutcomeUnknown,
                null, "ROUTE_RECEIPT_LOOKUP_FAILED", error.GetType().Name, approvalReference);
        }
        if (receipt is null)
            return Outcome(prior.CardReference, prior.IdempotencyKey, CardActivationOutcomeStatuses.OutcomeUnknown,
                null, "ROUTE_NO_RECORD", "Processor has no record of the activation instruction", approvalReference);
        return await CompleteCardAsync(gate, prior.CardReference, prior.IdempotencyKey, receipt, approvalReference,
            correlationId, cancellationToken);
    }

    private async Task<CardActivationOutcome> ActivateOneAsync(TeamsCardProgramGateEntity gate,
        CardActivationBatchManifest manifest, CardActivationCandidate card, string idempotencyKey,
        Guid correlationId, CancellationToken cancellationToken)
    {
        var approvalReference = gate.ApprovalReference!;
        CardActivationReceipt receipt;
        try
        {
            receipt = await activationProcessor.ActivateCardAsync(new CardActivationInstruction(
                gate.ProgramId, manifest.BatchId, manifest.BinReference, card.CardReference,
                manifest.FundingSourceReference, approvalReference, idempotencyKey, correlationId),
                cancellationToken);
        }
        catch (CardProgramRouteUnavailableException error)
        {
            return Outcome(card.CardReference, idempotencyKey, CardActivationOutcomeStatuses.Failed,
                null, "ROUTE_UNAVAILABLE", error.Message, approvalReference);
        }
        catch (Exception error) when (error is not OperationCanceledException)
        {
            return Outcome(card.CardReference, idempotencyKey, CardActivationOutcomeStatuses.OutcomeUnknown,
                null, "ROUTE_OUTCOME_UNKNOWN", error.GetType().Name, approvalReference);
        }
        return await CompleteCardAsync(gate, card.CardReference, idempotencyKey, receipt, approvalReference,
            correlationId, cancellationToken);
    }

    /// <summary>Marks a card activated only after the processor receipt is verified and the register is updated.</summary>
    private async Task<CardActivationOutcome> CompleteCardAsync(TeamsCardProgramGateEntity gate, string cardReference,
        string idempotencyKey, CardActivationReceipt receipt, string approvalReference, Guid correlationId,
        CancellationToken cancellationToken)
    {
        if (!receipt.Success)
            return Outcome(cardReference, idempotencyKey, CardActivationOutcomeStatuses.Failed,
                receipt, receipt.FailureCode ?? "PROCESSOR_DECLINED", receipt.Detail, approvalReference);

        ReceiptVerification verification;
        if (!string.Equals(receipt.CardReference, cardReference, StringComparison.Ordinal)
            || !string.Equals(receipt.IdempotencyKey, idempotencyKey, StringComparison.Ordinal)
            || string.IsNullOrWhiteSpace(receipt.ReceiptId))
        {
            verification = new ReceiptVerification(false, "RECEIPT_BINDING_MISMATCH");
        }
        else
        {
            try
            {
                verification = await activationProcessor.VerifyReceiptAsync(receipt, correlationId, cancellationToken);
            }
            catch (Exception error) when (error is not OperationCanceledException)
            {
                verification = new ReceiptVerification(false, $"RECEIPT_VERIFICATION_FAILED:{error.GetType().Name}");
            }
        }
        if (!verification.Verified)
            return Outcome(cardReference, idempotencyKey, CardActivationOutcomeStatuses.Unverified,
                receipt, "RECEIPT_UNVERIFIED", verification.Detail, approvalReference);

        try
        {
            await lifecycleRegister.MarkActivatedAsync(gate.ProgramId, cardReference, receipt,
                approvalReference, correlationId, cancellationToken);
        }
        catch (Exception error) when (error is not OperationCanceledException)
        {
            return Outcome(cardReference, idempotencyKey, CardActivationOutcomeStatuses.Unverified,
                receipt, "LIFECYCLE_REGISTER_UPDATE_FAILED", error.GetType().Name, approvalReference);
        }
        return Outcome(cardReference, idempotencyKey, CardActivationOutcomeStatuses.Activated,
            receipt, null, verification.Detail, approvalReference);
    }

    private CardActivationOutcome Outcome(string cardReference, string idempotencyKey, string status,
        CardActivationReceipt? receipt, string? failureCode, string? detail, string? approvalReference) => new()
    {
        CardReference = cardReference,
        IdempotencyKey = idempotencyKey,
        ApprovalReference = approvalReference,
        Status = status,
        ProcessorReference = receipt?.ProcessorReference,
        ReceiptId = receipt?.ReceiptId,
        FailureCode = failureCode,
        Detail = detail,
        UpdatedAtUtc = UtcNow,
    };

    private bool IsFreshlyInFlight(TeamsCardProgramGateEntity gate)
        => gate.ExecutionState == GateExecutionStates.Executing
           && gate.ExecutionStartedAt is { } started && UtcNow - started < InFlightWindow;

    private async Task<bool> TryClaimExecutionAsync(TeamsCardProgramGateEntity gate, Guid correlationId,
        CancellationToken cancellationToken)
    {
        // A fresh in-flight execution is never doubled; a stale one is reconciled by idempotency key.
        if (IsFreshlyInFlight(gate))
            return false;
        gate.ExecutionState = GateExecutionStates.Executing;
        gate.ExecutionStartedAt = UtcNow;
        gate.LastCorrelationId = correlationId;
        try
        {
            await store.SaveAsync(gate, cancellationToken);
            return true;
        }
        catch (CardProgramGateConcurrencyException)
        {
            return false;
        }
    }

    private async Task<GateExecutionResult> RefuseAsync(CardProgramGateKind kind, TeamsCardProgramGateEntity gate,
        string? actor, IReadOnlyList<string> blockers, Guid correlationId, CancellationToken cancellationToken)
    {
        await store.AuditAsync(
            kind == CardProgramGateKind.BinGoLive ? "BIN_GO_LIVE_EXECUTION_REFUSED" : "CARD_ACTIVATION_EXECUTION_REFUSED",
            correlationId, success: false, actor,
            new { gateKind = gate.GateKind, programId = gate.ProgramId, approvalReference = gate.ApprovalReference, blockers },
            "EXECUTION_REFUSED", cancellationToken);
        logger.LogWarning(
            "Card program execution refused; gate={Gate} program={ProgramId} blockers={Blockers} correlationId={CorrelationId}",
            gate.GateKind, gate.ProgramId, string.Join(",", blockers), correlationId);
        return kind == CardProgramGateKind.BinGoLive
            ? BinResult(gate, executed: false, refused: true, blockers,
                Deserialize<ProductionExecutionReceipt>(gate.ExecutionReceiptJson), correlationId)
            : CardResult(gate, executed: false, refused: true, blockers, ReadOutcomes(gate), correlationId);
    }

    private async Task<GateExecutionResult> RouteFaultAsync(CardProgramGateKind kind, TeamsCardProgramGateEntity gate,
        string? actor, string code, Exception error, bool keepState, Guid correlationId, CancellationToken cancellationToken)
    {
        if (!keepState)
        {
            gate.ExecutionState = GateExecutionStates.Failed;
            gate.ExecutionCompletedAt = UtcNow;
        }
        await store.SaveAsync(gate, cancellationToken);
        await store.AuditAsync("BIN_GO_LIVE_ROUTE_FAULT", correlationId, success: false, actor,
            new { programId = gate.ProgramId, approvalReference = gate.ApprovalReference, code,
                errorType = error.GetType().Name, executionState = gate.ExecutionState },
            code, cancellationToken);
        logger.LogError("BIN go-live route fault; code={Code} errorType={ErrorType} correlationId={CorrelationId}",
            code, error.GetType().Name, correlationId);
        return BinResult(gate, executed: false, refused: false, new[] { code },
            Deserialize<ProductionExecutionReceipt>(gate.ExecutionReceiptJson), correlationId);
    }

    private static GateExecutionResult BinResult(TeamsCardProgramGateEntity gate, bool executed, bool refused,
        IReadOnlyList<string> blockers, ProductionExecutionReceipt? receipt, Guid correlationId) => new()
    {
        GateKind = gate.GateKind,
        ProgramId = gate.ProgramId,
        Executed = executed,
        Refused = refused,
        Blockers = blockers,
        ExecutionState = gate.ExecutionState,
        ProductionStatus = gate.ProductionStatus,
        ApprovalReference = gate.ApprovalReference,
        ProductionReceipt = receipt,
        CorrelationId = correlationId,
    };

    private static GateExecutionResult CardResult(TeamsCardProgramGateEntity gate, bool executed, bool refused,
        IReadOnlyList<string> blockers, IReadOnlyList<CardActivationOutcome> outcomes, Guid correlationId) => new()
    {
        GateKind = gate.GateKind,
        ProgramId = gate.ProgramId,
        Executed = executed,
        Refused = refused,
        Blockers = blockers,
        ExecutionState = gate.ExecutionState,
        ProductionStatus = gate.ProductionStatus,
        ApprovalReference = gate.ApprovalReference,
        CardOutcomes = outcomes,
        CorrelationId = correlationId,
    };

    private static ProductionExecutionReceipt WithVerification(ProductionExecutionReceipt receipt,
        ReceiptVerification verification) => new()
    {
        ReceiptId = receipt.ReceiptId,
        Route = receipt.Route,
        IdempotencyKey = receipt.IdempotencyKey,
        Accepted = receipt.Accepted,
        ConfigurationSha256 = receipt.ConfigurationSha256,
        ApprovalReference = receipt.ApprovalReference,
        IssuedAtUtc = receipt.IssuedAtUtc,
        Detail = receipt.Detail,
        Verified = verification.Verified,
        VerificationDetail = verification.Detail,
        VerifiedAtUtc = verification.Verified ? DateTime.UtcNow : null,
    };

    private static List<CardActivationOutcome> ReadOutcomes(TeamsCardProgramGateEntity gate)
        => Deserialize<List<CardActivationOutcome>>(gate.ExecutionReceiptJson) ?? new List<CardActivationOutcome>();

    // ── Dashboard ─────────────────────────────────────────────────────────────

    public async Task<GateApprovalPanel> GetPanelAsync(CardProgramGateKind kind, string programId,
        CancellationToken cancellationToken = default)
    {
        programId = NormalizeProgramId(programId);
        var gate = await store.FindAsync(kind, programId, cancellationToken);
        return gate is null ? EmptyPanel(kind, programId) : await BuildPanelAsync(kind, gate, cancellationToken);
    }

    public async Task<CardProgramApprovalDashboard> GetDashboardAsync(string programId,
        CancellationToken cancellationToken = default)
    {
        programId = NormalizeProgramId(programId);
        return new CardProgramApprovalDashboard
        {
            ProgramId = programId,
            GeneratedAtUtc = UtcNow,
            BinGoLive = await GetPanelAsync(CardProgramGateKind.BinGoLive, programId, cancellationToken),
            CardActivation = await GetPanelAsync(CardProgramGateKind.CardActivation, programId, cancellationToken),
        };
    }

    private GateApprovalPanel EmptyPanel(CardProgramGateKind kind, string programId) => new()
    {
        Title = kind.PanelTitle(),
        GateKind = kind.ToWire(),
        ProgramId = programId,
        AssignedApprover = _options.AuthorizedApproverDisplayName,
        ProductionStatus = kind == CardProgramGateKind.BinGoLive
            ? GateProductionStatuses.NotLive : GateProductionStatuses.NotActivated,
        ExecutionBlockers = new[] { "READINESS_NOT_EVALUATED", "NO_APPROVAL_REQUESTED" },
        Controls = new[] { GateControls.ViewEvidence },
    };

    private async Task<GateApprovalPanel> BuildPanelAsync(CardProgramGateKind kind, TeamsCardProgramGateEntity gate,
        CancellationToken cancellationToken)
    {
        var report = TryReadReport(gate.ReadinessReportJson);
        var mandatory = report?.Requirements.Count ?? 0;
        var passed = report?.Requirements.Count(r => r.Outcome == nameof(RequirementOutcome.Passed)) ?? 0;
        var (blockers, request, chainValid) = await VerifyApprovalAsync(kind, gate, report, cancellationToken);
        if (kind == CardProgramGateKind.CardActivation)
        {
            var binGate = await store.FindAsync(CardProgramGateKind.BinGoLive, gate.ProgramId, cancellationToken);
            if (binGate is null || binGate.ProductionStatus != GateProductionStatuses.Live
                || binGate.ExecutionState != GateExecutionStates.Verified)
                blockers.Add("BIN_PRODUCTION_NOT_VERIFIED");
        }
        if (gate.ExecutionState == GateExecutionStates.Verified)
            blockers.Add("ALREADY_EXECUTED");
        if (gate.ExecutionState == GateExecutionStates.Executing)
            blockers.Add("EXECUTION_IN_PROGRESS");
        var eligible = blockers.Count == 0;

        var controls = new List<string> { GateControls.ViewEvidence };
        if (gate.ReadinessStatus == GateReadinessStatuses.Ready
            && GateApprovalStates.AllowsNewRequest(gate.ApprovalState)
            && gate.ExecutionState != GateExecutionStates.Verified)
            controls.Insert(0, GateControls.RequestApproval);
        if (gate.ApprovalReference is not null)
        {
            controls.Add(GateControls.ViewApproval);
            if (gate.ApprovalState == GateApprovalStates.PendingApproval)
                controls.Add(GateControls.RefreshDecision);
            controls.Add(GateControls.ViewAuditTrail);
        }
        if (eligible)
            controls.Add(kind == CardProgramGateKind.BinGoLive
                ? GateControls.ExecuteGoLive : GateControls.ActivateEligibleCards);

        return new GateApprovalPanel
        {
            Title = kind.PanelTitle(),
            GateKind = gate.GateKind,
            ProgramId = gate.ProgramId,
            ReadinessStatus = gate.ReadinessStatus,
            ApprovalStatus = gate.ApprovalState,
            ApprovalStatusReason = gate.ApprovalStateReason,
            AssignedApprover = _options.AuthorizedApproverDisplayName,
            ApprovalReference = gate.ApprovalReference,
            RequestTimestampUtc = gate.ApprovalRequestedAt,
            ExpiryTimestampUtc = gate.ApprovalExpiresAt,
            EvidenceCompleteness = new EvidenceCompleteness(passed, mandatory, mandatory > 0 && passed == mandatory),
            ExecutionEligible = eligible,
            ExecutionBlockers = blockers.Distinct(StringComparer.Ordinal).ToList(),
            ExecutionState = gate.ExecutionState,
            ProductionStatus = gate.ProductionStatus,
            ProductionReceipt = ProductionReceiptSummary(kind, gate),
            TeamsDeepLink = request?.TeamsDeepLink,
            ApprovalIntegrity = request is null ? null : BuildIntegrity(kind, request, chainValid),
            Controls = controls,
        };
    }

    private static string? ProductionReceiptSummary(CardProgramGateKind kind, TeamsCardProgramGateEntity gate)
    {
        if (kind == CardProgramGateKind.BinGoLive)
        {
            var receipt = Deserialize<ProductionExecutionReceipt>(gate.ExecutionReceiptJson);
            return receipt is null ? null
                : $"{receipt.ReceiptId} ({(receipt.Verified ? "verified" : "unverified")} via {receipt.Route})";
        }
        var outcomes = ReadOutcomes(gate);
        if (outcomes.Count == 0) return null;
        var activated = outcomes.Count(o => o.Status == CardActivationOutcomeStatuses.Activated);
        var attempted = outcomes.Count(o => o.Status != CardActivationOutcomeStatuses.NotEligible);
        return $"{activated} of {attempted} eligible cards activated with verified processor receipts";
    }

    private ApprovalIntegrityRecord BuildIntegrity(CardProgramGateKind kind, M365ApprovalRequestDto request,
        bool? chainValid)
    {
        var decision = request.Stages.SelectMany(s => s.Decisions).OrderByDescending(d => d.DecidedAt).FirstOrDefault();
        return new ApprovalIntegrityRecord
        {
            ApprovalReference = request.Reference,
            ApprovalType = kind == CardProgramGateKind.BinGoLive ? "BIN_PRODUCTION_GO_LIVE" : "KOREONE_CARD_ACTIVATION",
            RequestedBy = request.RequestedByDisplayName ?? request.RequestingAgentId,
            AuthorizedApprover = _options.AuthorizedApproverDisplayName,
            ConfigurationId = request.ConfigurationId,
            ConfigurationSha256 = request.ConfigurationSha256,
            Environment = request.Environment,
            CreatedAtUtc = request.CreatedAt,
            ExpiresAtUtc = request.ExpiresAt,
            Decision = decision?.DecisionString ?? request.StatusString,
            DecidedAtUtc = decision?.DecidedAt ?? request.CompletedAt,
            CorrelationId = request.CorrelationId,
            AuditReceipt = request.AuditHeadHash,
            AuditChainValid = chainValid,
        };
    }

    public async Task<GateEvidenceView> GetEvidenceAsync(CardProgramGateKind kind, string programId,
        CancellationToken cancellationToken = default)
    {
        programId = NormalizeProgramId(programId);
        var gate = await store.FindAsync(kind, programId, cancellationToken);
        var report = TryReadReport(gate?.ReadinessReportJson);
        return new GateEvidenceView
        {
            GateKind = kind.ToWire(),
            ProgramId = programId,
            Report = report,
            ReportIntegrityValid = report is not null
                && string.Equals(Seal(report).ReportSha256, report.ReportSha256, StringComparison.Ordinal)
                && string.Equals(report.ReportSha256, gate!.ReadinessReportSha256, StringComparison.Ordinal),
        };
    }

    public async Task<GateAuditView> GetAuditTrailAsync(CardProgramGateKind kind, string programId,
        CancellationToken cancellationToken = default)
    {
        programId = NormalizeProgramId(programId);
        var gate = await store.FindAsync(kind, programId, cancellationToken);
        if (gate?.ApprovalReference is null)
            return new GateAuditView { GateKind = kind.ToWire(), ProgramId = programId };
        return new GateAuditView
        {
            GateKind = kind.ToWire(),
            ProgramId = programId,
            ApprovalReference = gate.ApprovalReference,
            ChainValid = await approvals.VerifyAuditChainAsync(gate.ApprovalReference, cancellationToken),
            Events = await approvals.GetAuditAsync(gate.ApprovalReference, cancellationToken),
        };
    }

    // ── Automated workflow (spec §18) ─────────────────────────────────────────

    public async Task<GateWorkflowAdvanceResult> AdvanceAsync(string programId, Guid correlationId,
        CancellationToken cancellationToken = default)
    {
        programId = NormalizeProgramId(programId);
        correlationId = EnsureCorrelation(correlationId);
        var steps = new List<string>();

        var binReady = await AdvanceGateAsync(CardProgramGateKind.BinGoLive, programId, steps, correlationId, cancellationToken);
        if (binReady)
            await AdvanceGateAsync(CardProgramGateKind.CardActivation, programId, steps, correlationId, cancellationToken);
        else
            steps.Add("EVALUATE_CARD_READINESS:WAITING_FOR_BIN_PRODUCTION");

        steps.Add("UPDATE_AUDIT_REGISTER");
        await store.AuditAsync("CARD_PROGRAM_WORKFLOW_ADVANCED", correlationId, success: true,
            _options.RequestingAgentId, new { programId, steps }, null, cancellationToken);
        return new GateWorkflowAdvanceResult
        {
            ProgramId = programId,
            Steps = steps,
            Dashboard = await GetDashboardAsync(programId, cancellationToken),
            CorrelationId = correlationId,
        };
    }

    /// <summary>Advances one gate; returns true when its production outcome is verified.</summary>
    private async Task<bool> AdvanceGateAsync(CardProgramGateKind kind, string programId, List<string> steps,
        Guid correlationId, CancellationToken cancellationToken)
    {
        var label = kind == CardProgramGateKind.BinGoLive ? "BIN" : "CARD";
        var gate = await store.GetOrCreateAsync(kind, programId, cancellationToken);
        if (gate.ExecutionState == GateExecutionStates.Verified)
        {
            steps.Add($"{label}:VERIFIED");
            return true;
        }

        var evaluation = await EvaluateAndPersistAsync(kind, gate, correlationId, cancellationToken);
        steps.Add($"EVALUATE_{label}_READINESS:{evaluation.Report.Status}");
        await SyncDecisionAsync(gate, correlationId, cancellationToken);

        if (GateApprovalStates.AllowsNewRequest(gate.ApprovalState))
        {
            // A human REJECT (or an unanswered, expired request) is never re-raised automatically;
            // only a never-requested gate or one invalidated by configuration drift is.
            var autoRequestable = gate.ApprovalState == GateApprovalStates.NotRequested
                || (gate.ApprovalState == GateApprovalStates.Cancelled
                    && gate.ApprovalStateReason == ConfigurationDriftReason);
            if (!autoRequestable)
            {
                steps.Add($"{label}_APPROVAL_{gate.ApprovalState}:AWAITING_EXPLICIT_REQUEST");
                return false;
            }
            if (!evaluation.Report.IsReady || !_options.AutoRequestApproval || !ApproverConfigured())
                return false;
            try
            {
                await RequestApprovalAsync(kind, programId, correlationId, cancellationToken);
                steps.Add(kind == CardProgramGateKind.BinGoLive ? "REQUEST_BIN_APPROVAL" : "REQUEST_CARD_ACTIVATION_APPROVAL");
            }
            catch (Exception error) when (error is ArgumentException or InvalidOperationException)
            {
                steps.Add($"REQUEST_{label}_APPROVAL:FAILED");
                await store.AuditAsync("CARD_PROGRAM_APPROVAL_REQUEST_FAILED", correlationId, success: false,
                    _options.RequestingAgentId, new { gateKind = kind.ToWire(), programId, error = error.Message },
                    "APPROVAL_REQUEST_FAILED", cancellationToken);
            }
            steps.Add("WAIT_FOR_HUMAN_DECISION");
            return false;
        }

        if (gate.ApprovalState == GateApprovalStates.PendingApproval)
        {
            steps.Add("WAIT_FOR_HUMAN_DECISION");
            return false;
        }

        if (gate.ApprovalState != GateApprovalStates.Approved)
            return false;

        steps.Add("VERIFY_APPROVAL");
        var autoRunnable = gate.ExecutionState is GateExecutionStates.NotExecuted
            or GateExecutionStates.Executing or GateExecutionStates.ExecutedUnverified;
        if (!_options.AutoExecuteOnApproval || !autoRunnable)
            return false;

        var result = await ExecuteAsync(kind, programId, _options.RequestingAgentId, correlationId, cancellationToken);
        steps.Add(kind == CardProgramGateKind.BinGoLive
            ? $"EXECUTE_BIN_GO_LIVE:{(result.Refused ? "REFUSED" : result.ExecutionState)}"
            : $"ACTIVATE_ELIGIBLE_CARDS:{(result.Refused ? "REFUSED" : result.ExecutionState)}");
        steps.Add(kind == CardProgramGateKind.BinGoLive
            ? $"VERIFY_PRODUCTION_RECEIPT:{result.ProductionStatus}"
            : $"VERIFY_PROCESSOR_RECEIPTS:{result.ProductionStatus}");
        return result.ExecutionState == GateExecutionStates.Verified;
    }

    // ── Helpers ───────────────────────────────────────────────────────────────

    private bool ApproverConfigured()
        => Guid.TryParse(_options.AuthorizedApproverAadId, out var id) && id != Guid.Empty;

    private string RequireApproverConfiguration()
    {
        if (!ApproverConfigured())
            throw new InvalidOperationException(
                "CardProgramGates:AuthorizedApproverAadId is not configured — card-program gates fail closed");
        return Guid.Parse(_options.AuthorizedApproverAadId).ToString("D");
    }

    private async Task ReportEvidenceFailureAsync(CardProgramGateKind kind, string programId, Exception error,
        Guid correlationId, CancellationToken cancellationToken)
    {
        logger.LogError("Card program evidence register unavailable; gate={Gate} errorType={ErrorType} correlationId={CorrelationId}",
            kind.ToWire(), error.GetType().Name, correlationId);
        await store.AuditAsync("CARD_PROGRAM_EVIDENCE_UNAVAILABLE", correlationId, success: false,
            _options.RequestingAgentId, new { gateKind = kind.ToWire(), programId, errorType = error.GetType().Name },
            "ROUTE_EVIDENCE_REGISTER_UNAVAILABLE", cancellationToken);
    }

    private static string NormalizeProgramId(string programId)
    {
        var value = programId?.Trim() ?? string.Empty;
        if (value.Length is 0 or > 64 || !SafeIdentifier().IsMatch(value))
            throw new ArgumentException("programId must be 1-64 characters [A-Za-z0-9._-]", nameof(programId));
        return value;
    }

    private static Guid EnsureCorrelation(Guid correlationId) => correlationId == Guid.Empty ? Guid.NewGuid() : correlationId;

    private static GateReadinessReport Seal(GateReadinessReport report)
    {
        var unsealed = report with { ReportSha256 = string.Empty };
        return report with { ReportSha256 = Sha256Hex(JsonSerializer.Serialize(unsealed, CanonicalJson)) };
    }

    private static GateReadinessReport? TryReadReport(string? json)
    {
        if (string.IsNullOrWhiteSpace(json)) return null;
        try
        {
            return JsonSerializer.Deserialize<GateReadinessReport>(json);
        }
        catch (JsonException)
        {
            return null;
        }
    }

    private static T? Deserialize<T>(string? json) where T : class
    {
        if (string.IsNullOrWhiteSpace(json)) return null;
        try
        {
            return JsonSerializer.Deserialize<T>(json);
        }
        catch (JsonException)
        {
            return null;
        }
    }

    internal static string ComputeBinConfigurationSha(BinProductionConfiguration config, IReadOnlyCollection<string> excludedSettings)
    {
        var settings = new SortedDictionary<string, string>(StringComparer.Ordinal);
        foreach (var (key, value) in config.Settings)
            if (!excludedSettings.Contains(key, StringComparer.Ordinal))
                settings[key] = value;
        return Sha256Hex(JsonSerializer.Serialize(new
        {
            programId = config.ProgramId,
            binReference = config.BinReference,
            issuerReference = config.IssuerReference,
            schemeNetwork = config.SchemeNetwork,
            processorReference = config.ProcessorReference,
            configurationVersion = config.ConfigurationVersion,
            settings,
        }, CanonicalJson));
    }

    internal static string ComputeManifestSha(CardActivationBatchManifest manifest)
        => Sha256Hex(JsonSerializer.Serialize(new
        {
            batchId = manifest.BatchId,
            programId = manifest.ProgramId,
            binReference = manifest.BinReference,
            fundingSourceReference = manifest.FundingSourceReference,
            fundingSourceKoreOwned = manifest.FundingSourceKoreOwned,
            maxAuthorizedExposure = manifest.MaxAuthorizedExposure,
            exposureCurrency = manifest.ExposureCurrency,
            cards = manifest.Cards.OrderBy(c => c.CardReference, StringComparer.Ordinal).Select(c => new
            {
                cardReference = c.CardReference,
                cardholderReference = c.CardholderReference,
                eligible = c.Eligible,
                ineligibilityReason = c.IneligibilityReason,
            }),
        }, CanonicalJson));

    private static string Sha256Hex(string value)
        => Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(value))).ToLowerInvariant();

    private static bool IsSha256(string? value) => value is not null && Sha256Pattern().IsMatch(value);

    [GeneratedRegex("^[A-Za-z0-9._-]+$")]
    private static partial Regex SafeIdentifier();

    [GeneratedRegex("^[A-Z]{3}$")]
    private static partial Regex CurrencyCode();

    [GeneratedRegex("^[0-9a-fA-F]{64}$")]
    private static partial Regex Sha256Pattern();
}
