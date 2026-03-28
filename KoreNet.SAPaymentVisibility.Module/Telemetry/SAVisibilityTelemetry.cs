using System.Diagnostics;
using System.Diagnostics.Metrics;
using KoreNet.SAPaymentVisibility.Module.Models;

namespace KoreNet.SAPaymentVisibility.Module.Telemetry;

public sealed class SAVisibilityTelemetry
{
    public static readonly string ServiceName = "sa-payment-visibility";
    public static readonly string ServiceVersion = "77777.7.7";
    public static readonly ActivitySource ActivitySource = new(ServiceName, ServiceVersion);

    private readonly Meter _meter;

    private readonly Counter<long> _stateTransitions;
    private readonly Counter<long> _paymentsInitiated;
    private readonly Counter<long> _paymentsReconciled;
    private readonly Counter<long> _samosReconciliations;
    private readonly Counter<long> _samosReconciliationFailures;
    private readonly Counter<long> _sarbReportMatches;
    private readonly Counter<long> _missingSamosReferences;
    private readonly Counter<long> _ledgerVerificationSuccesses;
    private readonly Counter<long> _ledgerVerificationFailures;
    private readonly Counter<long> _complianceHolds;
    private readonly Counter<long> _complianceHoldReleases;
    private readonly Counter<long> _ficReportsGenerated;
    private readonly Counter<long> _valueDateValidationSuccesses;
    private readonly Counter<long> _valueDateValidationFailures;
    private readonly Counter<long> _channelSyncSuccesses;
    private readonly Counter<long> _channelSyncDivergences;
    private readonly Counter<long> _suspenseDetections;
    private readonly Counter<long> _suspenseResolutions;
    private readonly Counter<long> _auditLogEntries;
    private readonly Counter<long> _auditChainVerificationSuccesses;
    private readonly Counter<long> _auditChainVerificationFailures;
    private readonly Counter<long> _eventsPublished;
    private readonly Counter<long> _eventPublishFailures;

    private readonly Histogram<double> _paymentAmounts;
    private readonly Histogram<double> _amountDiscrepancies;
    private readonly Histogram<double> _stateTransitionDuration;

    private readonly UpDownCounter<long> _activeComplianceHolds;
    private readonly UpDownCounter<long> _unresolvedSuspense;

    public SAVisibilityTelemetry(IMeterFactory meterFactory)
    {
        _meter = meterFactory.Create(ServiceName, ServiceVersion);

        _stateTransitions = _meter.CreateCounter<long>("sa.payment.state_transitions.total", description: "Total SA payment state transitions");
        _paymentsInitiated = _meter.CreateCounter<long>("sa.payment.initiated.total", description: "Total SA payments initiated");
        _paymentsReconciled = _meter.CreateCounter<long>("sa.payment.reconciled.total", description: "Total SA payments reconciled");
        _samosReconciliations = _meter.CreateCounter<long>("sa.payment.samos.reconciliations.total", description: "Total SAMOS reconciliations");
        _samosReconciliationFailures = _meter.CreateCounter<long>("sa.payment.samos.reconciliation_failures.total", description: "Total SAMOS reconciliation failures");
        _sarbReportMatches = _meter.CreateCounter<long>("sa.payment.sarb.report_matches.total", description: "Total SARB daily report matches");
        _missingSamosReferences = _meter.CreateCounter<long>("sa.payment.samos.missing_references.total", description: "Total missing SAMOS references");
        _ledgerVerificationSuccesses = _meter.CreateCounter<long>("sa.payment.ledger.verification_success.total", description: "Total ledger verification successes");
        _ledgerVerificationFailures = _meter.CreateCounter<long>("sa.payment.ledger.verification_failures.total", description: "Total ledger verification failures");
        _complianceHolds = _meter.CreateCounter<long>("sa.payment.compliance.holds.total", description: "Total compliance holds applied");
        _complianceHoldReleases = _meter.CreateCounter<long>("sa.payment.compliance.hold_releases.total", description: "Total compliance holds released");
        _ficReportsGenerated = _meter.CreateCounter<long>("sa.payment.compliance.fic_reports.total", description: "Total FIC reports generated");
        _valueDateValidationSuccesses = _meter.CreateCounter<long>("sa.payment.value_date.validation_success.total", description: "Total value date validation successes");
        _valueDateValidationFailures = _meter.CreateCounter<long>("sa.payment.value_date.validation_failures.total", description: "Total value date validation failures");
        _channelSyncSuccesses = _meter.CreateCounter<long>("sa.payment.channel_sync.success.total", description: "Total channel sync successes");
        _channelSyncDivergences = _meter.CreateCounter<long>("sa.payment.channel_sync.divergences.total", description: "Total channel sync divergences");
        _suspenseDetections = _meter.CreateCounter<long>("sa.payment.suspense.detections.total", description: "Total suspense account detections");
        _suspenseResolutions = _meter.CreateCounter<long>("sa.payment.suspense.resolutions.total", description: "Total suspense resolutions");
        _auditLogEntries = _meter.CreateCounter<long>("sa.payment.audit.entries.total", description: "Total audit log entries");
        _auditChainVerificationSuccesses = _meter.CreateCounter<long>("sa.payment.audit.chain_verification_success.total", description: "Total audit chain verification successes");
        _auditChainVerificationFailures = _meter.CreateCounter<long>("sa.payment.audit.chain_verification_failures.total", description: "Total audit chain verification failures");
        _eventsPublished = _meter.CreateCounter<long>("sa.payment.events.published.total", description: "Total events published to Service Bus");
        _eventPublishFailures = _meter.CreateCounter<long>("sa.payment.events.publish_failures.total", description: "Total event publish failures");

        _paymentAmounts = _meter.CreateHistogram<double>("sa.payment.amount.zar", unit: "ZAR", description: "SA payment amounts in ZAR");
        _amountDiscrepancies = _meter.CreateHistogram<double>("sa.payment.samos.amount_discrepancy.zar", unit: "ZAR", description: "SAMOS amount discrepancies");
        _stateTransitionDuration = _meter.CreateHistogram<double>("sa.payment.state_transition.duration_ms", unit: "ms", description: "State transition processing duration");

        _activeComplianceHolds = _meter.CreateUpDownCounter<long>("sa.payment.compliance.active_holds", description: "Current active compliance holds");
        _unresolvedSuspense = _meter.CreateUpDownCounter<long>("sa.payment.suspense.unresolved", description: "Current unresolved suspense detections");
    }

    public void RecordStateTransition(SAPaymentState toState, PasaRailType rail)
    {
        _stateTransitions.Add(1,
            new KeyValuePair<string, object?>("state", toState.ToString()),
            new KeyValuePair<string, object?>("rail", rail.ToString()));
    }

    public void RecordPaymentInitiated(PasaRailType rail, decimal amount)
    {
        _paymentsInitiated.Add(1, new KeyValuePair<string, object?>("rail", rail.ToString()));
        _paymentAmounts.Record((double)amount, new KeyValuePair<string, object?>("rail", rail.ToString()));
    }

    public void RecordPaymentReconciled(PasaRailType rail)
    {
        _paymentsReconciled.Add(1, new KeyValuePair<string, object?>("rail", rail.ToString()));
    }

    public void RecordSamosReconciliation(bool matched)
    {
        if (matched)
            _samosReconciliations.Add(1);
        else
            _samosReconciliationFailures.Add(1);
    }

    public void RecordSarbReportMatch() => _sarbReportMatches.Add(1);
    public void RecordMissingSamosReference() => _missingSamosReferences.Add(1);
    public void RecordAmountDiscrepancy(decimal discrepancy) => _amountDiscrepancies.Record((double)discrepancy);

    public void RecordLedgerVerificationSuccess() => _ledgerVerificationSuccesses.Add(1);
    public void RecordLedgerVerificationFailure(string failureType) =>
        _ledgerVerificationFailures.Add(1, new KeyValuePair<string, object?>("failure_type", failureType));

    public void RecordComplianceHold(ComplianceHoldType holdType)
    {
        _complianceHolds.Add(1, new KeyValuePair<string, object?>("hold_type", holdType.ToString()));
        _activeComplianceHolds.Add(1);
    }

    public void RecordComplianceHoldRelease(ComplianceHoldType holdType)
    {
        _complianceHoldReleases.Add(1, new KeyValuePair<string, object?>("hold_type", holdType.ToString()));
        _activeComplianceHolds.Add(-1);
    }

    public void RecordFicReportGenerated() => _ficReportsGenerated.Add(1);

    public void RecordValueDateValidationSuccess() => _valueDateValidationSuccesses.Add(1);
    public void RecordValueDateValidationFailure(string reason) =>
        _valueDateValidationFailures.Add(1, new KeyValuePair<string, object?>("reason", reason));

    public void RecordChannelSyncSuccess(PasaRailType rail) =>
        _channelSyncSuccesses.Add(1, new KeyValuePair<string, object?>("rail", rail.ToString()));
    public void RecordChannelSyncDivergence(PasaRailType rail) =>
        _channelSyncDivergences.Add(1, new KeyValuePair<string, object?>("rail", rail.ToString()));

    public void RecordSuspenseDetection(string accountId)
    {
        _suspenseDetections.Add(1);
        _unresolvedSuspense.Add(1);
    }

    public void RecordSuspenseResolution()
    {
        _suspenseResolutions.Add(1);
        _unresolvedSuspense.Add(-1);
    }

    public void RecordAuditLogEntry(string eventType) =>
        _auditLogEntries.Add(1, new KeyValuePair<string, object?>("event_type", eventType));
    public void RecordAuditChainVerificationSuccess() => _auditChainVerificationSuccesses.Add(1);
    public void RecordAuditChainVerificationFailure() => _auditChainVerificationFailures.Add(1);

    public void RecordHashChainVerificationSuccess() => _auditChainVerificationSuccesses.Add(1, new KeyValuePair<string, object?>("source", "ledger_posting"));
    public void RecordHashChainVerificationFailure() => _auditChainVerificationFailures.Add(1, new KeyValuePair<string, object?>("source", "ledger_posting"));

    public void RecordEventPublished(string eventType) =>
        _eventsPublished.Add(1, new KeyValuePair<string, object?>("event_type", eventType));
    public void RecordEventPublishFailure(string eventType) =>
        _eventPublishFailures.Add(1, new KeyValuePair<string, object?>("event_type", eventType));
}
