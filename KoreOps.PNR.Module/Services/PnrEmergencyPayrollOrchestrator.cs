using System.Globalization;
using System.Text;
using Common.Fabric.Audit;
using Common.Fabric.SettlementTruth;
using KoreOps.PNR.Module.Models;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreOps.PNR.Module.Services;

public interface IPnrEmergencyPayrollOrchestrator
{
    Task<EmergencyPayrollOperationResult> InitiateAsync(EmergencyPayrollInitiateRequest request, CancellationToken ct);
    Task<EmergencyPayrollOperationResult> RecordApprovalAsync(string ticketId, EmergencyPayrollApproveRequest request, CancellationToken ct);
    Task<EmergencyPayrollOperationResult> RecordPayslipDeliveryAsync(string ticketId, EmergencyPayrollPayslipDeliveryRequest request, CancellationToken ct);
    Task<EmergencyPayrollOperationResult> SendMt199Async(string ticketId, CancellationToken ct);
    Task<EmergencyPayrollOperationResult> RecordMt199AckAsync(string ticketId, EmergencyPayrollMt199AckRequest request, CancellationToken ct);
    Task<EmergencyPayrollOperationResult> ExecutePaymentsAsync(string ticketId, CancellationToken ct);
    Task<EmergencyPayrollOperationResult> VerifyAsync(string ticketId, CancellationToken ct);
    EmergencyPayrollRelease? GetRelease(string ticketId);
    EmergencyPayrollReportPack? BuildReportPack(string ticketId);
    string BuildTeamsMessage(EmergencyPayrollRelease release, string cadence);
}

public sealed class PnrEmergencyPayrollOrchestrator : IPnrEmergencyPayrollOrchestrator
{
    private const string ChiefFinancialOfficerAuthorityRef = "Zaheer Sheikh CFO";
    private const string ChiefExecutiveOfficerAuthorityRef = "Bryan Maiden CEO";
    private const string ProcessAckAuthorityRef = "The Operator Ops";
    private const string RequiredApprovalStatement = "APPROVED FOR EMERGENCY PAYROLL RELEASE";

    private static readonly string[] RequiredApprovalAuthorityRefs =
    {
        ChiefFinancialOfficerAuthorityRef,
        ChiefExecutiveOfficerAuthorityRef
    };

    private readonly IEmergencyPayrollStateStore _store;
    private readonly IEmergencyPayrollRosterLoader _rosterLoader;
    private readonly IPnrEmergencyPayrollCrmClient _crm;
    private readonly IPnrExecutionGateService _gates;
    private readonly IPnrGoLiveStateStore _goLive;
    private readonly IPnrEventBusPublisher _eventBus;
    private readonly IPnrEmergencyPayrollPaymentRailExecutor _rails;
    private readonly IAuditTrail _auditTrail;
    private readonly IConfiguration _configuration;
    private readonly ILogger<PnrEmergencyPayrollOrchestrator> _logger;

    public PnrEmergencyPayrollOrchestrator(
        IEmergencyPayrollStateStore store,
        IEmergencyPayrollRosterLoader rosterLoader,
        IPnrEmergencyPayrollCrmClient crm,
        IPnrExecutionGateService gates,
        IPnrGoLiveStateStore goLive,
        IPnrEventBusPublisher eventBus,
        IPnrEmergencyPayrollPaymentRailExecutor rails,
        IAuditTrail auditTrail,
        IConfiguration configuration,
        ILogger<PnrEmergencyPayrollOrchestrator> logger)
    {
        _store = store;
        _rosterLoader = rosterLoader;
        _crm = crm;
        _gates = gates;
        _goLive = goLive;
        _eventBus = eventBus;
        _rails = rails;
        _auditTrail = auditTrail;
        _configuration = configuration;
        _logger = logger;
    }

    public async Task<EmergencyPayrollOperationResult> InitiateAsync(
        EmergencyPayrollInitiateRequest request,
        CancellationToken ct)
    {
        if (_goLive.IsKillSwitchArmed)
            return Halt(null, "GLOBAL KILL-SWITCH ARMED", EmergencyPayrollPhase.Halted);

        var gate = _gates.Evaluate(PnrDomain.Payment, hasExplicitApproval: false);
        if (!gate.Allowed && !_goLive.IsGoLiveArmed)
            return Halt(null, gate.Reason, EmergencyPayrollPhase.Halted);

        if (!request.ConfirmTeamsVisibilityPosted)
            return Halt(null, "Teams visibility not confirmed - post Ops channel message first (A2)", EmergencyPayrollPhase.Halted);

        EmergencyPayrollRosterFile roster;
        string rosterHash;
        try
        {
            (roster, rosterHash) = await _rosterLoader.LoadAndHashAsync(request.EncryptedRosterPath, ct);
        }
        catch (Exception ex)
        {
            return Halt(null, $"Roster load failed: {ex.Message}", EmergencyPayrollPhase.Halted);
        }

        var correlationId = Guid.NewGuid();
        var ticketId = $"EPR-{DateTime.UtcNow:yyyyMMddHHmmss}-{correlationId.ToString()[..8].ToUpperInvariant()}";
        var runDate = request.PayrollRunDate ?? DateOnly.FromDateTime(DateTime.UtcNow);
        var totals = roster.Employees
            .GroupBy(e => e.Currency.ToUpperInvariant())
            .ToDictionary(g => g.Key, g => g.Sum(x => x.Amount));

        var payments = roster.Employees.Select(MapPaymentLine).ToList();
        var sourceSsi = _configuration["PnrEmergencyPayroll:SourceSsiRef"] ?? "KORE-FNB-TREASURY-ZAR-001";

        var release = new EmergencyPayrollRelease
        {
            TicketId = ticketId,
            CorrelationId = correlationId,
            BatchName = request.BatchName,
            PayrollRunDate = runDate,
            PayrollRosterHash = rosterHash,
            EmployeeCount = roster.Employees.Count,
            TotalAmountByCurrency = totals,
            SourceAccountLabel = _configuration["PnrEmergencyPayroll:SourceAccountLabel"]
                ?? "The 4one7 Movement NPO (FNB)",
            SourceSsiRef = sourceSsi,
            Phase = EmergencyPayrollPhase.AwaitingApproval,
            Payments = payments,
            TeamsVisibilityLog = new List<string>
            {
                $"[{DateTime.UtcNow:O}] INIT: {request.TeamsPostReference ?? "manual-post"}"
            },
            CreatedAtUtc = DateTime.UtcNow
        };

        var crmCaseId = await _crm.CreateTicketAsync(release, roster.Employees, ct);
        release = release with
        {
            CrmCaseId = crmCaseId,
            CrmAnchored = !string.IsNullOrEmpty(crmCaseId),
            Phase = string.IsNullOrEmpty(crmCaseId) && _crm.IsConfigured
                ? EmergencyPayrollPhase.Halted
                : EmergencyPayrollPhase.AwaitingApproval,
            HaltReason = string.IsNullOrEmpty(crmCaseId) && _crm.IsConfigured
                ? "CRM ticket creation failed (A1)"
                : null
        };

        if (!_crm.IsConfigured)
        {
            release = release with
            {
                Phase = EmergencyPayrollPhase.TicketCreated,
                HaltReason = "CRM not configured - local ticket only; anchor in CRM before execution"
            };
        }

        _store.Save(release);
        await PublishEventAsync(PnrTopicRegistry.TicketCreated, release, ct);
        await _auditTrail.LogAsync("EmergencyPayrollInitiated", new { release.TicketId, release.CorrelationId, release.PayrollRosterHash });

        var teamsMsg = BuildTeamsMessage(release, "ticket-created");
        return new EmergencyPayrollOperationResult
        {
            Success = release.Phase != EmergencyPayrollPhase.Halted,
            Halted = release.Phase == EmergencyPayrollPhase.Halted,
            Error = release.HaltReason,
            TicketId = ticketId,
            CorrelationId = correlationId,
            Phase = release.Phase,
            TeamsMessage = teamsMsg,
            NextAction = "Await dual approval from Zaheer Sheikh CFO and Bryan Maiden CEO",
            Release = release
        };
    }

    public async Task<EmergencyPayrollOperationResult> RecordApprovalAsync(
        string ticketId,
        EmergencyPayrollApproveRequest request,
        CancellationToken ct)
    {
        var release = RequireRelease(ticketId);
        if (release is null) return NotFound(ticketId);

        var authorityRef = CanonicalApprovalAuthorityRef(request.ApprovedBy);
        if (authorityRef is null)
            return Halt(release, $"Approver not authorised: {request.ApprovedBy}", release.Phase);

        var approvalStatement = request.ApprovalStatement.Trim();
        if (!IsWrittenApprovalStatementAccepted(approvalStatement))
            return Halt(release, "Written approval statement must contain APPROVED FOR EMERGENCY PAYROLL RELEASE", release.Phase);

        if (release.ApprovalAuthorityRefs.Any(a => SameAuthority(a.AuthorityRef, authorityRef)))
            return Halt(release, $"Duplicate approval authority: {authorityRef}", release.Phase);

        if (!string.IsNullOrEmpty(release.CrmCaseId))
            await _crm.RecordApprovalAsync(release.CrmCaseId, request, ct);

        var approvals = release.ApprovalAuthorityRefs
            .Concat(new[] { new EmergencyPayrollApprovalRef(authorityRef, approvalStatement, DateTime.UtcNow) })
            .ToList();
        var missing = MissingApprovalAuthorityRefs(approvals).ToList();
        var approved = missing.Count == 0;
        var updated = release with
        {
            Phase = approved ? EmergencyPayrollPhase.Approved : EmergencyPayrollPhase.AwaitingApproval,
            ApprovalAuthorityRefs = approvals,
            ApprovedBy = approved ? string.Join(" + ", approvals.Select(a => a.AuthorityRef)) : null,
            ApprovedAtUtc = approved ? DateTime.UtcNow : null,
            HaltReason = null,
            TeamsVisibilityLog = AppendLog(release, approved ? "DUAL_APPROVED" : $"APPROVAL_RECORDED:{authorityRef}")
        };
        _store.Save(updated);
        await PublishEventAsync(approved ? PnrTopicRegistry.ApprovalApproved : PnrTopicRegistry.ApprovalRequested, updated, ct);

        if (!approved)
            return Ok(updated, BuildTeamsMessage(updated, "approval-recorded"),
                $"Await remaining dual approval from {string.Join(", ", missing)}");

        return Ok(updated, BuildTeamsMessage(updated, "approved"),
            "Send MT199 pre-advice to Standard Bank; process acknowledgement must resolve to The Operator Ops before execution");
    }

    public async Task<EmergencyPayrollOperationResult> RecordPayslipDeliveryAsync(
        string ticketId,
        EmergencyPayrollPayslipDeliveryRequest request,
        CancellationToken ct)
    {
        var release = RequireRelease(ticketId);
        if (release is null) return NotFound(ticketId);

        var record = new PayslipDeliveryRecord
        {
            Method = request.DeliveryMethod,
            SuccessCount = request.SuccessCount,
            Exceptions = request.ExceptionEmails?.ToList() ?? new List<string>(),
            PortalReference = request.PortalReference,
            MessageIds = request.EncryptedEmailMessageIds?.ToList() ?? new List<string>(),
            RecordedAtUtc = DateTime.UtcNow
        };

        var updated = release with { PayslipDelivery = record };
        _store.Save(updated);
        await _auditTrail.LogAsync("EmergencyPayrollPayslipDelivery", new { ticketId, request.DeliveryMethod, request.SuccessCount });
        return Ok(updated, null, "Payslip delivery recorded");
    }

    public async Task<EmergencyPayrollOperationResult> SendMt199Async(string ticketId, CancellationToken ct)
    {
        var release = RequireRelease(ticketId);
        if (release is null) return NotFound(ticketId);

        var gateErr = RequireApproved(release);
        if (gateErr is not null) return Halt(release, gateErr, release.Phase);

        var mt199Ref = $"MT199-EPR-{DateTime.UtcNow:yyyyMMddHHmmss}";
        var mt199Text = BuildMt199Text(release, mt199Ref);
        var mt199Rail = await _rails.SendMt199Async(release, mt199Text, mt199Ref, ct);
        if (!mt199Rail.Success)
            return Halt(release, $"MT199 transmission failed: {mt199Rail.Error}", release.Phase);

        var updated = release with
        {
            Phase = EmergencyPayrollPhase.Mt199Sent,
            Mt199Text = mt199Text,
            Mt199Reference = mt199Rail.ExternalRef ?? mt199Ref,
            Mt199SentAtUtc = DateTime.UtcNow,
            TeamsVisibilityLog = AppendLog(release, "MT199_SENT")
        };
        _store.Save(updated);
        await PublishEventAsync(PnrTopicRegistry.Acknowledged, updated, ct);
        await _auditTrail.LogAsync("EmergencyPayrollMt199Sent", new { ticketId, mt199Ref = updated.Mt199Reference });

        return Ok(updated, BuildTeamsMessage(updated, "mt199-sent"),
            "Record The Operator Ops process acknowledgement via POST .../mt199/ack before executing payments; bank ACK/NACK is captured after rail submission");
    }

    public async Task<EmergencyPayrollOperationResult> RecordMt199AckAsync(
        string ticketId,
        EmergencyPayrollMt199AckRequest request,
        CancellationToken ct)
    {
        var release = RequireRelease(ticketId);
        if (release is null) return NotFound(ticketId);

        if (release.Phase != EmergencyPayrollPhase.Mt199Sent && !request.BypassAckWithCorridorRule)
            return Halt(release, "MT199 must be sent before ACK can be recorded", release.Phase);

        var processAck = CanonicalProcessAckAuthorityRef(request.AcknowledgedBy);
        if (processAck is null)
            return Halt(release, "Process acknowledgement must resolve to The Operator Ops", release.Phase);

        var updated = release with
        {
            Phase = EmergencyPayrollPhase.AckReceived,
            Mt199AckReference = string.IsNullOrWhiteSpace(request.AckReference) ? null : request.AckReference,
            Mt199AckAtUtc = string.IsNullOrWhiteSpace(request.AckReference) ? null : DateTime.UtcNow,
            ProcessAcknowledgedBy = processAck,
            ProcessAcknowledgedAtUtc = DateTime.UtcNow,
            TeamsVisibilityLog = AppendLog(release, string.IsNullOrWhiteSpace(request.AckReference) ? "PROCESS_ACK_RECORDED" : "ACK_RECEIVED")
        };
        _store.Save(updated);
        await _auditTrail.LogAsync("EmergencyPayrollMt199Ack", new { ticketId, request.AckReference, processAck });
        return Ok(updated, BuildTeamsMessage(updated, string.IsNullOrWhiteSpace(request.AckReference) ? "process-ack-recorded" : "ack-received"), "POST .../execute to transmit EFT and pacs.008");
    }

    public async Task<EmergencyPayrollOperationResult> ExecutePaymentsAsync(string ticketId, CancellationToken ct)
    {
        var release = RequireRelease(ticketId);
        if (release is null) return NotFound(ticketId);

        if (release.Phase != EmergencyPayrollPhase.AckReceived)
            return Halt(release, "Process acknowledgement gate not satisfied — no EFT/pacs.008", release.Phase);

        var payGate = _gates.Evaluate(PnrDomain.Payment, hasExplicitApproval: true);
        if (!payGate.Allowed)
            return Halt(release, payGate.Reason, release.Phase);

        if (!HasRequiredApprovals(release))
            return Halt(release, "Dual approval not complete (Zaheer Sheikh CFO + Bryan Maiden CEO)", release.Phase);

        if (!SameAuthority(release.ProcessAcknowledgedBy, ProcessAckAuthorityRef))
            return Halt(release, "Process acknowledgement missing from The Operator Ops", release.Phase);

        // GUARD — durable internal-outcome decision: marking the batch Executed is an
        // internal outcome advancing the workflow, so a durable decision must exist
        // first. Absent/conflicting/ambiguous authority fails closed automatically.
        var execScope = "EmergencyPayrollExecution";
        await PnrSettlementTruthGuards.DecisionLedger.DecideAsync(new InternalOutcomeDecisionRequest(
            PaymentId: ticketId,
            Scope: execScope,
            ProposedOutcome: ProposedInternalOutcome.InternallySettled,
            CandidateAuthorities: new[] { ProcessAckAuthorityRef },
            RuleId: PaymentTruthControls.RuleId,
            RuleVersion: PaymentTruthControls.RuleVersion,
            EvidenceRef: $"{release.Mt199Reference}|{release.PayrollRosterHash}",
            Decider: "PNR-EMERGENCY-PAYROLL-ORCHESTRATOR",
            NextAuthorisedAction: "MARK_EXECUTED"), ct);
        var execVerdict = await PnrSettlementTruthGuards.DecisionLedger.AuthorizeAdvancementAsync(
            ticketId, execScope, "MARK_EXECUTED", ct);
        if (!execVerdict.Allowed)
        {
            return Halt(release,
                $"Execution outcome cannot advance the workflow ({execVerdict.Code}): {execVerdict.Detail}",
                release.Phase);
        }

        var eftBatchRef = $"EFT-BATCH-EPR-{DateTime.UtcNow:yyyyMMddHHmmss}";
        var updatedPayments = new List<EmergencyPayrollPaymentLine>();

        foreach (var line in release.Payments)
        {
            if (line.Status == EmergencyPayrollPaymentStatus.Hold)
            {
                updatedPayments.Add(line);
                continue;
            }

            if (string.IsNullOrWhiteSpace(line.SsiRef))
            {
                updatedPayments.Add(line with
                {
                    Status = EmergencyPayrollPaymentStatus.Hold,
                    HoldReason = "MISSING SSI ? HOLD (A5)"
                });
                continue;
            }

            EmergencyPayrollPaymentLine executed;
            if (line.Rail == EmergencyPayrollRail.Eft)
            {
                var eft = await _rails.ExecuteEftAsync(release, line, eftBatchRef, ct);
                if (!eft.Success)
                {
                    updatedPayments.Add(line with
                    {
                        Status = EmergencyPayrollPaymentStatus.Rejected,
                        HoldReason = eft.Error
                    });
                    continue;
                }
                executed = line with
                {
                    Status = EmergencyPayrollPaymentStatus.Sent,
                    Mt199Reference = release.Mt199Reference,
                    EftBatchReference = eft.Reference,
                    SentAtUtc = DateTime.UtcNow
                };
            }
            else
            {
                var pacs = await _rails.ExecutePacs008Async(release, line, ct);
                if (!pacs.Success)
                {
                    updatedPayments.Add(line with
                    {
                        Status = EmergencyPayrollPaymentStatus.Rejected,
                        HoldReason = pacs.Error
                    });
                    continue;
                }
                executed = line with
                {
                    Status = EmergencyPayrollPaymentStatus.Sent,
                    Mt199Reference = release.Mt199Reference,
                    Uetr = pacs.Uetr,
                    EftBatchReference = pacs.Reference,
                    SentAtUtc = DateTime.UtcNow
                };
            }

            updatedPayments.Add(executed);
        }

        var updated = release with
        {
            Phase = EmergencyPayrollPhase.Executed,
            EftBatchReference = eftBatchRef,
            Payments = updatedPayments,
            TeamsVisibilityLog = AppendLog(release, "EXECUTED")
        };
        _store.Save(updated);
        await PublishEventAsync(PnrTopicRegistry.Executed, updated, ct);
        await _auditTrail.LogAsync("EmergencyPayrollExecuted", new { ticketId, eftBatchRef });

        return Ok(updated, BuildTeamsMessage(updated, "executed"), "POST .../verify after reconciliation");
    }

    public async Task<EmergencyPayrollOperationResult> VerifyAsync(string ticketId, CancellationToken ct)
    {
        var release = RequireRelease(ticketId);
        if (release is null) return NotFound(ticketId);

        if (release.Phase != EmergencyPayrollPhase.Executed)
            return Halt(release, "Execution must complete before verification", release.Phase);

        var sent = release.Payments.Count(p => p.Status == EmergencyPayrollPaymentStatus.Sent);
        if (sent + release.Payments.Count(p => p.Status == EmergencyPayrollPaymentStatus.Hold) != release.EmployeeCount)
            return Halt(release, "Count mismatch - STOP and escalate (A7)", release.Phase);

        var verifyGate = _gates.Evaluate(PnrDomain.Release, hasExplicitApproval: true, hasVerification: true);
        if (!verifyGate.Allowed)
            return Halt(release, verifyGate.Reason, release.Phase);

        // GUARD — completion claim: 'Verified' asserts end-to-end payroll completion.
        // That requires authenticated beneficiary-credit evidence per payment; this
        // path only ever records rail transport acknowledgements, so the claim fails
        // closed, the outstanding leg stays open, and reconciliation continues.
        // Internal rail posting is never promoted to beneficiary credit.
        var creditOutstanding = new List<string>();
        foreach (var line in release.Payments.Where(p => p.Status == EmergencyPayrollPaymentStatus.Sent))
        {
            var projection = await PnrSettlementTruthGuards.EvidenceRegister.ProjectAsync(
                $"EPR-{ticketId}-{line.BeneficiaryId}", ct);
            if (!projection.BeneficiaryCredited)
            {
                creditOutstanding.Add($"{line.BeneficiaryId} (facts: {string.Join(",", projection.RecordedClasses)})");
            }
        }

        if (creditOutstanding.Count > 0)
        {
            var decision = PaymentTruthControls.EvaluateCompletionClaim(
                scope: "EmergencyPayrollVerification",
                paymentIdentity: ticketId,
                evidenceRef: release.EftBatchReference ?? string.Empty,
                decider: "PNR-EMERGENCY-PAYROLL-ORCHESTRATOR");

            await _auditTrail.LogAsync("EmergencyPayrollVerification.Blocked", new
            {
                ticketId,
                decision.DecisionRecordId,
                Decision = decision.Decision.ToString(),
                decision.RuleId,
                decision.RuleVersion,
                decision.Reason,
                beneficiaryCreditOutstanding = creditOutstanding.Count
            });

            return Halt(release,
                $"Verification refused ({decision.Code}): beneficiary credit is outstanding for " +
                $"{creditOutstanding.Count} payment(s) — rail acknowledgement is not beneficiary credit. " +
                $"Decision {decision.DecisionRecordId}; reconciliation continues.",
                release.Phase);
        }

        var updated = release with
        {
            Phase = EmergencyPayrollPhase.Verified,
            VerifiedAtUtc = DateTime.UtcNow,
            TeamsVisibilityLog = AppendLog(release, "VERIFIED")
        };
        _store.Save(updated);
        await PublishEventAsync(PnrTopicRegistry.Verified, updated, ct);

        return Ok(updated, BuildTeamsMessage(updated, "verified"), "Attach report pack to CRM and close ticket");
    }

    public EmergencyPayrollRelease? GetRelease(string ticketId) => _store.Get(ticketId);

    public EmergencyPayrollReportPack? BuildReportPack(string ticketId)
    {
        var release = _store.Get(ticketId);
        if (release is null) return null;

        var qrPayloads = release.Payments.Select(p =>
            $"{release.TicketId}|{release.CorrelationId}|{p.BeneficiaryId}|{p.Rail}|{p.Amount}|{p.Currency}|{p.Uetr ?? p.EftBatchReference ?? "N/A"}|{release.PayrollRosterHash}"
        ).ToList();

        qrPayloads.Insert(0,
            $"{release.TicketId}|{release.CorrelationId}|MT199|MT199|0|N/A|{release.Mt199Reference}|{release.PayrollRosterHash}");

        return new EmergencyPayrollReportPack
        {
            TicketId = release.TicketId,
            CorrelationId = release.CorrelationId,
            Register = release.Payments,
            QrPayloads = qrPayloads,
            Summary = new EmergencyPayrollExecutionSummary
            {
                TotalProcessed = release.Payments.Count(p => p.Status == EmergencyPayrollPaymentStatus.Sent),
                TotalValueByCurrency = release.TotalAmountByCurrency,
                EftCount = release.Payments.Count(p => p.Rail == EmergencyPayrollRail.Eft && p.Status == EmergencyPayrollPaymentStatus.Sent),
                Pacs008Count = release.Payments.Count(p => p.Rail == EmergencyPayrollRail.Pacs008 && p.Status == EmergencyPayrollPaymentStatus.Sent),
                HoldCount = release.Payments.Count(p => p.Status == EmergencyPayrollPaymentStatus.Hold),
                ExceptionCount = release.PayslipDelivery?.Exceptions.Count ?? 0,
                Approver = release.ApprovedBy,
                ApprovedAtUtc = release.ApprovedAtUtc,
                ApprovalAuthorityRefs = release.ApprovalAuthorityRefs.Select(a => a.AuthorityRef).ToList(),
                ProcessAckAuthorityRef = release.ProcessAcknowledgedBy,
                ProcessAcknowledgedAtUtc = release.ProcessAcknowledgedAtUtc,
                Mt199Reference = release.Mt199Reference
            }
        };
    }

    public string BuildTeamsMessage(EmergencyPayrollRelease release, string cadence) => cadence switch
    {
        "ticket-created" =>
            $"?? EMERGENCY PAYROLL (PNR) - Ticket {release.TicketId} created + awaiting approval\n" +
            $"Batch: {release.BatchName} | Run: {release.PayrollRunDate:yyyy-MM-dd} | Employees: {release.EmployeeCount}\n" +
            $"Totals: {FormatTotals(release.TotalAmountByCurrency)} | RosterHash: {release.PayrollRosterHash[..16]}—\n" +
            $"Source: {release.SourceAccountLabel} (SSI: {release.SourceSsiRef}) | CRM: {release.CrmCaseId ?? "pending"}\n" +
            "Required approvals: Zaheer Sheikh CFO + Bryan Maiden CEO; process ACK: The Operator Ops",
        "approval-recorded" =>
            $"? APPROVAL RECORDED - {release.TicketId}\n" +
            $"Recorded: {string.Join(" + ", release.ApprovalAuthorityRefs.Select(a => a.AuthorityRef))}\n" +
            $"Outstanding: {string.Join(", ", MissingApprovalAuthorityRefs(release.ApprovalAuthorityRefs))}",
        "approved" =>
            $"? APPROVED - {release.TicketId} by {release.ApprovedBy} @ {release.ApprovedAtUtc:O}\n" +
            "Next: MT199 pre-advice to Standard Bank; record The Operator Ops process ACK before execution",
        "mt199-sent" =>
            $"?? MT199 SENT - {release.TicketId} | Ref: {release.Mt199Reference}\n" +
            "Awaiting The Operator Ops process ACK; bank ACK/NACK is captured after rail submission",
        "ack-received" =>
            $"? ACK RECEIVED - {release.TicketId} | ACK: {release.Mt199AckReference}\n" +
            $"Process ACK: {release.ProcessAcknowledgedBy} @ {release.ProcessAcknowledgedAtUtc:O}\n" +
            "Executing EFT (ZA) + pacs.008 (INTL) T+0",
        "process-ack-recorded" =>
            $"? PROCESS ACK RECORDED - {release.TicketId}\n" +
            $"Process ACK: {release.ProcessAcknowledgedBy} @ {release.ProcessAcknowledgedAtUtc:O}\n" +
            "Bank ACK/NACK captured after rail submission; POST .../execute to transmit EFT and pacs.008",
        "executed" =>
            $"? EXECUTION COMPLETE - {release.TicketId} | EFT batch: {release.EftBatchReference}\n" +
            $"Sent: {release.Payments.Count(p => p.Status == EmergencyPayrollPaymentStatus.Sent)} | " +
            $"HOLD: {release.Payments.Count(p => p.Status == EmergencyPayrollPaymentStatus.Hold)} | Reconciliation pending",
        "verified" =>
            $"? VERIFIED - {release.TicketId}\n" +
            $"Processed: {release.Payments.Count(p => p.Status == EmergencyPayrollPaymentStatus.Sent)} | " +
            $"Holds: {release.Payments.Count(p => p.Status == EmergencyPayrollPaymentStatus.Hold)} | " +
            $"Approvers: {release.ApprovedBy} | Process ACK: {release.ProcessAcknowledgedBy}",
        "halt" =>
            $"? HALT - {release.TicketId}\nReason: {release.HaltReason}",
        _ => $"EPR {release.TicketId} - Phase: {release.Phase}"
    };

    private static string BuildMt199Text(EmergencyPayrollRelease release, string mt199Ref)
    {
        var sb = new StringBuilder();
        sb.AppendLine("NON-VALUE PAYROLL PRE-ADVICE - REQUEST ACKNOWLEDGEMENT");
        sb.AppendLine($"Batch: {release.BatchName} | CRM/Ticket: {release.TicketId}");
        sb.AppendLine($"Payments: {release.EmployeeCount} | Value date: T+0 ({release.PayrollRunDate:yyyy-MM-dd})");
        sb.AppendLine($"Totals: {FormatTotals(release.TotalAmountByCurrency)}");
        sb.AppendLine($"Source: {release.SourceAccountLabel} (SSI Ref: {release.SourceSsiRef})");
        sb.AppendLine("Please ACK receipt and confirm corridor readiness / any missing SSI requirements.");
        sb.AppendLine($"Reference: {mt199Ref} | RosterHash: {release.PayrollRosterHash}");
        return sb.ToString();
    }

    private static EmergencyPayrollPaymentLine MapPaymentLine(EmergencyPayrollRosterLine line)
    {
        var isZa = string.Equals(line.Country, "ZA", StringComparison.OrdinalIgnoreCase)
            && string.Equals(line.Currency, "ZAR", StringComparison.OrdinalIgnoreCase);
        var rail = line.Rail != default
            ? line.Rail
            : isZa ? EmergencyPayrollRail.Eft : EmergencyPayrollRail.Pacs008;

        var missingSsi = string.IsNullOrWhiteSpace(line.SsiRef);
        return new EmergencyPayrollPaymentLine
        {
            BeneficiaryId = line.BeneficiaryId,
            Amount = line.Amount,
            Currency = line.Currency.ToUpperInvariant(),
            Rail = rail,
            MaskedBankRef = Mask(line.BankBranch ?? line.Bic),
            SsiRef = line.SsiRef,
            DestinationAccountNumber = line.DestinationAccountNumber,
            DestinationAccountHolder = line.DestinationAccountHolder,
            DestinationBranchCode = line.DestinationBranchCode ?? line.BankBranch,
            DestinationBankName = line.DestinationBankName,
            BeneficiaryBic = line.Bic,
            Status = missingSsi ? EmergencyPayrollPaymentStatus.Hold : EmergencyPayrollPaymentStatus.Pending,
            HoldReason = missingSsi ? "MISSING SSI ? HOLD" : null
        };
    }

    private static string? Mask(string? value)
    {
        if (string.IsNullOrWhiteSpace(value) || value.Length <= 4) return "****";
        return new string('*', value.Length - 4) + value[^4..];
    }

    private static string FormatTotals(Dictionary<string, decimal> totals) =>
        string.Join(", ", totals.Select(kv => $"{kv.Key} {kv.Value.ToString("N2", CultureInfo.InvariantCulture)}"));

    private static List<string> AppendLog(EmergencyPayrollRelease release, string evt)
    {
        var log = new List<string>(release.TeamsVisibilityLog) { $"[{DateTime.UtcNow:O}] {evt}" };
        return log;
    }

    private async Task PublishEventAsync(string eventType, EmergencyPayrollRelease release, CancellationToken ct)
    {
        await _eventBus.PublishAsync(new PnrEventEnvelope
        {
            EventType = eventType,
            CorrelationId = release.CorrelationId,
            CausationId = Guid.NewGuid(),
            TenantId = _configuration["PnrControlPlane:TenantId"] ?? "korenet-production",
            Payload = new { release.TicketId, release.Phase, release.BatchName }
        }, ct);
    }

    private EmergencyPayrollRelease? RequireRelease(string ticketId) => _store.Get(ticketId);

    private static string? RequireApproved(EmergencyPayrollRelease release) =>
        release.Phase is EmergencyPayrollPhase.Approved or EmergencyPayrollPhase.Mt199Sent
            or EmergencyPayrollPhase.AckReceived or EmergencyPayrollPhase.Executed
            or EmergencyPayrollPhase.Verified
            ? HasRequiredApprovals(release) ? null : "Awaiting dual approval (A3)"
            : "Awaiting dual approval from Zaheer Sheikh CFO and Bryan Maiden CEO (A3)";

    private static bool HasRequiredApprovals(EmergencyPayrollRelease release) =>
        RequiredApprovalAuthorityRefs.All(required =>
            release.ApprovalAuthorityRefs.Any(a => SameAuthority(a.AuthorityRef, required)));

    private static IEnumerable<string> MissingApprovalAuthorityRefs(IEnumerable<EmergencyPayrollApprovalRef> approvals) =>
        RequiredApprovalAuthorityRefs.Where(required => approvals.All(a => !SameAuthority(a.AuthorityRef, required)));

    private static string? CanonicalApprovalAuthorityRef(string? authorityRef) =>
        RequiredApprovalAuthorityRefs.FirstOrDefault(required => SameAuthority(authorityRef, required));

    private static string? CanonicalProcessAckAuthorityRef(string? authorityRef) =>
        SameAuthority(authorityRef, ProcessAckAuthorityRef) ? ProcessAckAuthorityRef : null;

    private static bool SameAuthority(string? left, string right) =>
        NormalizeAuthorityRef(left) == NormalizeAuthorityRef(right);

    private static string NormalizeAuthorityRef(string? value) =>
        string.Concat((value ?? string.Empty).Where(char.IsLetterOrDigit)).ToUpperInvariant();

    private static bool IsWrittenApprovalStatementAccepted(string approvalStatement) =>
        approvalStatement.Contains(RequiredApprovalStatement, StringComparison.OrdinalIgnoreCase);

    private static EmergencyPayrollOperationResult Ok(
        EmergencyPayrollRelease release, string? teams, string next) => new()
    {
        Success = true,
        TicketId = release.TicketId,
        CorrelationId = release.CorrelationId,
        Phase = release.Phase,
        TeamsMessage = teams,
        NextAction = next,
        Release = release
    };

    private static EmergencyPayrollOperationResult Halt(
        EmergencyPayrollRelease? release, string reason, EmergencyPayrollPhase phase) => new()
    {
        Success = false,
        Halted = true,
        Error = reason,
        TicketId = release?.TicketId,
        CorrelationId = release?.CorrelationId,
        Phase = phase,
        TeamsMessage = release is not null
            ? $"? HALT - {release.TicketId}\nReason: {reason}"
            : $"? HALT\nReason: {reason}",
        Release = release
    };

    private static EmergencyPayrollOperationResult NotFound(string ticketId) => new()
    {
        Success = false,
        Error = $"Ticket not found: {ticketId}",
        Phase = EmergencyPayrollPhase.Halted
    };
}
