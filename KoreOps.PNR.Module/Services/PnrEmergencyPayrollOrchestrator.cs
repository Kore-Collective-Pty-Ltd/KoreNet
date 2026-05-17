using System.Globalization;
using System.Text;
using Common.Fabric.Audit;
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
    private static readonly HashSet<string> Authorisers = new(StringComparer.OrdinalIgnoreCase)
    {
        "guy@korenet.cloud",
        "millicent@korenet.cloud"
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
            return Halt(null, "Teams visibility not confirmed ù post Ops channel message first (A2)", EmergencyPayrollPhase.Halted);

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
        var sourceSsi = _configuration["PnrEmergencyPayroll:SourceSsiRef"] ?? "KORE-STD-SETTLEMENT-ZAR-001";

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
                ?? "Standard Bank Operational Account",
            SourceSsiRef = sourceSsi,
            Phase = EmergencyPayrollPhase.AwaitingApproval,
            Payments = payments,
            TeamsVisibilityLog = new List<string>
            {
                $"[{DateTime.UtcNow:O}] INIT: {request.TeamsPostReference ?? "manual-post"}"
            },
            CreatedAtUtc = DateTime.UtcNow
        };

        var crmCaseId = await _crm.CreateTicketAsync(release, ct);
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
                HaltReason = "CRM not configured ù local ticket only; anchor in CRM before execution"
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
            NextAction = "Await explicit CRM approval from guy@korenet.cloud or millicent@korenet.cloud",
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

        if (!Authorisers.Contains(request.ApprovedBy.Trim()))
            return Halt(release, $"Approver not authorised: {request.ApprovedBy}", release.Phase);

        if (!request.ApprovalStatement.Contains("APPROVED", StringComparison.OrdinalIgnoreCase))
            return Halt(release, "Approval statement must contain APPROVED FOR EMERGENCY PAYROLL RELEASE", release.Phase);

        if (!string.IsNullOrEmpty(release.CrmCaseId))
            await _crm.RecordApprovalAsync(release.CrmCaseId, request, ct);

        var updated = release with
        {
            Phase = EmergencyPayrollPhase.Approved,
            ApprovedBy = request.ApprovedBy,
            ApprovedAtUtc = DateTime.UtcNow,
            HaltReason = null,
            TeamsVisibilityLog = AppendLog(release, "APPROVED")
        };
        _store.Save(updated);
        await PublishEventAsync(PnrTopicRegistry.ApprovalApproved, updated, ct);

        return Ok(updated, BuildTeamsMessage(updated, "approved"), "Send MT199 pre-advice to Standard Bank");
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
            "Record bank ACK in CRM via POST .../mt199/ack before executing payments");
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

        if (!request.BypassAckWithCorridorRule && string.IsNullOrWhiteSpace(request.AckReference))
            return Halt(release, "ACK reference required (A4)", release.Phase);

        var updated = release with
        {
            Phase = EmergencyPayrollPhase.AckReceived,
            Mt199AckReference = request.AckReference,
            Mt199AckAtUtc = DateTime.UtcNow,
            TeamsVisibilityLog = AppendLog(release, "ACK_RECEIVED")
        };
        _store.Save(updated);
        await _auditTrail.LogAsync("EmergencyPayrollMt199Ack", new { ticketId, request.AckReference });
        return Ok(updated, BuildTeamsMessage(updated, "ack-received"), "POST .../execute to transmit EFT and pacs.008");
    }

    public async Task<EmergencyPayrollOperationResult> ExecutePaymentsAsync(string ticketId, CancellationToken ct)
    {
        var release = RequireRelease(ticketId);
        if (release is null) return NotFound(ticketId);

        if (release.Phase != EmergencyPayrollPhase.AckReceived)
            return Halt(release, "ACK gate not satisfied ù no EFT/pacs.008 (A4)", release.Phase);

        var payGate = _gates.Evaluate(PnrDomain.Payment, hasExplicitApproval: true);
        if (!payGate.Allowed)
            return Halt(release, payGate.Reason, release.Phase);

        if (release.ApprovedBy is null)
            return Halt(release, "No authoriser approval on record (A3)", release.Phase);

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
            return Halt(release, "Count mismatch ù STOP and escalate (A7)", release.Phase);

        var verifyGate = _gates.Evaluate(PnrDomain.Release, hasExplicitApproval: true, hasVerification: true);
        if (!verifyGate.Allowed)
            return Halt(release, verifyGate.Reason, release.Phase);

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
                Mt199Reference = release.Mt199Reference
            }
        };
    }

    public string BuildTeamsMessage(EmergencyPayrollRelease release, string cadence) => cadence switch
    {
        "ticket-created" =>
            $"?? EMERGENCY PAYROLL (PNR) ù Ticket {release.TicketId} created + awaiting approval\n" +
            $"Batch: {release.BatchName} | Run: {release.PayrollRunDate:yyyy-MM-dd} | Employees: {release.EmployeeCount}\n" +
            $"Totals: {FormatTotals(release.TotalAmountByCurrency)} | RosterHash: {release.PayrollRosterHash[..16]}ù\n" +
            $"Source: {release.SourceAccountLabel} (SSI: {release.SourceSsiRef}) | CRM: {release.CrmCaseId ?? "pending"}",
        "approved" =>
            $"? APPROVED ù {release.TicketId} by {release.ApprovedBy} @ {release.ApprovedAtUtc:O}\n" +
            "Next: MT199 pre-advice to Standard Bank",
        "mt199-sent" =>
            $"?? MT199 SENT ù {release.TicketId} | Ref: {release.Mt199Reference}\n" +
            "Awaiting bank ACK before EFT/pacs.008",
        "ack-received" =>
            $"? ACK RECEIVED ù {release.TicketId} | ACK: {release.Mt199AckReference}\n" +
            "Executing EFT (ZA) + pacs.008 (INTL) T+0",
        "executed" =>
            $"? EXECUTION COMPLETE ù {release.TicketId} | EFT batch: {release.EftBatchReference}\n" +
            $"Sent: {release.Payments.Count(p => p.Status == EmergencyPayrollPaymentStatus.Sent)} | " +
            $"HOLD: {release.Payments.Count(p => p.Status == EmergencyPayrollPaymentStatus.Hold)} | Reconciliation pending",
        "verified" =>
            $"? VERIFIED ù {release.TicketId}\n" +
            $"Processed: {release.Payments.Count(p => p.Status == EmergencyPayrollPaymentStatus.Sent)} | " +
            $"Holds: {release.Payments.Count(p => p.Status == EmergencyPayrollPaymentStatus.Hold)} | " +
            $"Approver: {release.ApprovedBy}",
        "halt" =>
            $"? HALT ù {release.TicketId}\nReason: {release.HaltReason}",
        _ => $"EPR {release.TicketId} ù Phase: {release.Phase}"
    };

    private static string BuildMt199Text(EmergencyPayrollRelease release, string mt199Ref)
    {
        var sb = new StringBuilder();
        sb.AppendLine("NON-VALUE PAYROLL PRE-ADVICE ù REQUEST ACKNOWLEDGEMENT");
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
            ? null
            : release.ApprovedBy is null
                ? "Awaiting authoriser approval (A3)"
                : "Approval required before MT199";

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
            ? $"? HALT ù {release.TicketId}\nReason: {reason}"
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
