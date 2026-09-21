using KoreNet.PreGenesisReadiness.Core.Enums;
using KoreNet.PreGenesisReadiness.Core.Interfaces;
using Microsoft.Extensions.Logging;

namespace KoreNet.PreGenesisReadiness.Application.Validators;

/// <summary>
/// Section 12 — Payment Remediation Readiness.
/// Validates ability to remediate outstanding and stuck payments.
/// Does NOT auto-remediate — validates the control plane only.
/// </summary>
public sealed class PaymentRemediationValidator : IReadinessValidator
{
    private readonly ILogger<PaymentRemediationValidator> _logger;

    public ReadinessDomain Domain => ReadinessDomain.PaymentRemediation;
    public int Order => 14;

    public PaymentRemediationValidator(ILogger<PaymentRemediationValidator> logger)
    {
        _logger = logger;
    }

    public async Task<DomainValidationResult> ValidateAsync(Guid tenantId, Guid runId, CancellationToken ct = default)
    {
        _logger.LogInformation("Executing payment remediation readiness checks. RunId={RunId}", runId);

        var checks = new List<CheckResult>
        {
            DataBackedCheck.NotYetImplemented(
                "unmatched_payment_detector_configured", "PaymentRemediation/Detector",
                "Unmatched payment detector configured", true),

            DataBackedCheck.NotYetImplemented(
                "mirror_account_anomaly_detector_configured", "PaymentRemediation/MirrorDetector",
                "Mirror-account anomaly detector configured", true),

            DataBackedCheck.NotYetImplemented(
                "suspense_mapping_exists", "PaymentRemediation/Suspense",
                "Suspense mapping exists", true),

            DataBackedCheck.NotYetImplemented(
                "exception_queues_configured", "PaymentRemediation/Queues",
                "Exception queues configured", true),

            DataBackedCheck.NotYetImplemented(
                "reconciliation_workers_available", "PaymentRemediation/Workers",
                "Reconciliation workers available", true),

            DataBackedCheck.NotYetImplemented(
                "force_posting_policy_enforced", "PaymentRemediation/ForcePost",
                "Force-posting not automatically permitted without policy", true),

            DataBackedCheck.NotYetImplemented(
                "case_management_exists", "PaymentRemediation/CaseManagement",
                "Case management exists for stuck items", true),

            DataBackedCheck.NotYetImplemented(
                "treasury_ownership_resolution_path", "PaymentRemediation/TreasuryResolution",
                "Treasury ownership resolution path exists", true),

            DataBackedCheck.NotYetImplemented(
                "ledger_correction_workflow_exists", "PaymentRemediation/LedgerCorrection",
                "Ledger correction workflow exists", true),

            DataBackedCheck.NotYetImplemented(
                "audit_logging_present", "PaymentRemediation/Audit",
                "Audit logging present for remediation actions", true)
        };

        await Task.CompletedTask;

        var (classification, score) = ReadinessClassifier.Classify(checks);
        _logger.LogInformation("Payment remediation readiness: {Classification}, Score={Score}", classification, score);

        return new DomainValidationResult(Domain, classification, checks, score);
    }

}
