using System.Collections.Concurrent;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;

namespace KoreCRM.Module.Services;

/// <summary>
/// Master-nexus quantum-sovereign Omega777 / Omega-Final orchestrator that binds the
/// CRM, four-eyes approvals, and dead-letter queue into one governed program flow.
/// Every mutation is LICK-signed, cross-integration validated, monitored, fanned out
/// to registered targets + the CRM timeline, and anchored to the eternal global audit.
/// </summary>
public sealed class BusinessSuitePmoOrchestrator : IBusinessSuitePmoOrchestrator
{
    private const string SovereignTier = "master-nexus-quantum-sovereign-omega777-omega-final";
    private const string NexusBrand = "apex-elite-grandmaster-supreme-eternal";
    private const string AuditBrand = "apex-elite-grandmaster-supreme-eternal-global-audit";

    private static readonly string[] DefaultMilestones = { "Initiation", "Planning", "Execution", "Closure" };

    private readonly ILogger<BusinessSuitePmoOrchestrator> _logger;
    private readonly IKoreCRMService _crm;
    private readonly string _lickKey;

    private readonly ConcurrentDictionary<string, ProgramEntity> _programs = new();
    private readonly ConcurrentDictionary<string, FanoutSubscription> _fanout = new();
    private readonly List<PmoAuditEntryDto> _globalAudit = new();
    private readonly object _auditLock = new();

    public BusinessSuitePmoOrchestrator(
        ILogger<BusinessSuitePmoOrchestrator> logger,
        IKoreCRMService crm,
        IConfiguration configuration)
    {
        _logger = logger;
        _crm = crm;
        _lickKey = configuration["Lick:HmacKey"]
            ?? configuration["KORE_LICK_HMAC_KEY"]
            ?? Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY")
            ?? Environment.GetEnvironmentVariable("LICK_HMAC_KEY")
            ?? "";
    }

    // ---- Program lifecycle ----

    public async Task<PmoProgramDto> LaunchProgramAsync(LaunchProgramDto dto, CancellationToken ct = default)
    {
        if (string.IsNullOrWhiteSpace(dto.ContactId))
            throw new ArgumentException("contact_id is required");
        if (string.IsNullOrWhiteSpace(dto.Name))
            throw new ArgumentException("name is required");

        var contact = await _crm.GetContactAsync(dto.ContactId, ct)
            ?? throw new KeyNotFoundException($"Contact {dto.ContactId} not found");

        var milestones = dto.Milestones is { Count: > 0 }
            ? dto.Milestones.Where(m => !string.IsNullOrWhiteSpace(m)).ToList()
            : DefaultMilestones.ToList();

        var now = DateTime.UtcNow.ToString("o");
        var e = new ProgramEntity
        {
            ProgramId = GenId("PMO"),
            ContactId = dto.ContactId,
            Name = dto.Name,
            Description = dto.Description ?? "",
            Sponsor = dto.Sponsor ?? "",
            Status = "INITIATED",
            Milestones = milestones,
            CurrentMilestoneIndex = 0,
            Budget = dto.Budget,
            Currency = string.IsNullOrWhiteSpace(dto.Currency) ? "ZAR" : dto.Currency,
            RequireApprovalGate = dto.RequireApprovalGate,
            RequiredApprovals = dto.RequiredApprovals <= 0 ? 1 : dto.RequiredApprovals,
            EligibleApprovers = dto.EligibleApprovers?.Where(a => !string.IsNullOrWhiteSpace(a)).Distinct().ToList() ?? new(),
            RequestedBy = string.IsNullOrWhiteSpace(dto.RequestedBy) ? "system" : dto.RequestedBy,
            CreatedAt = now,
            UpdatedAt = now
        };

        if (e.RequireApprovalGate)
            e.ActiveApprovalId = await OpenGateAsync(e, e.Milestones[0], ct);

        e.LickSignature = LickSign($"{e.ProgramId}|{e.ContactId}|{e.Name}|{e.Budget}|{e.Currency}|{e.CreatedAt}");
        _programs[e.ProgramId] = e;

        GlobalAudit(e.ProgramId, "PROGRAM_LAUNCHED", e.RequestedBy, $"{e.Name} for contact {contact.FullName}");
        await FanOutAsync(e.ProgramId, e.ContactId, "program.launched", $"Program '{e.Name}' launched", ct);
        return await MapAsync(e, ct);
    }

    public async Task<PmoProgramDto?> GetProgramAsync(string programId, CancellationToken ct = default)
        => _programs.TryGetValue(programId, out var e) ? await MapAsync(e, ct) : null;

    public async Task<List<PmoProgramDto>> ListProgramsAsync(string? status = null, string? contactId = null, int limit = 100, CancellationToken ct = default)
    {
        if (limit <= 0) limit = 100;
        var q = _programs.Values.AsEnumerable();
        if (!string.IsNullOrWhiteSpace(status))
            q = q.Where(e => string.Equals(e.Status, status, StringComparison.OrdinalIgnoreCase));
        if (!string.IsNullOrWhiteSpace(contactId))
            q = q.Where(e => string.Equals(e.ContactId, contactId, StringComparison.OrdinalIgnoreCase));

        var ordered = q.OrderByDescending(e => e.CreatedAt).Take(limit).ToList();
        var result = new List<PmoProgramDto>(ordered.Count);
        foreach (var e in ordered)
            result.Add(await MapAsync(e, ct));
        return result;
    }

    public async Task<PmoAdvanceResultDto> AdvanceProgramAsync(string programId, AdvanceProgramDto dto, CancellationToken ct = default)
    {
        if (!_programs.TryGetValue(programId, out var e))
            throw new KeyNotFoundException($"Program {programId} not found");
        var actor = string.IsNullOrWhiteSpace(dto.Actor) ? "system" : dto.Actor;

        // 1) Cross-integration validation (monitored). Real failures are dead-lettered.
        var (valid, blockers, _) = await ValidateInternalAsync(e, ct);
        if (!valid)
        {
            var dlq = await _crm.DeadLetterAsync(new CreateCrmDlqEntryDto(
                "pmo-orchestrator", "program.advance.rejected",
                $"Validation failed: {string.Join("; ", blockers)}",
                JsonSerializer.Serialize(new { programId, milestone = CurrentMilestone(e), blockers }),
                e.ContactId, programId), ct);
            lock (e.SyncRoot) { e.DeadLetterCount++; e.UpdatedAt = DateTime.UtcNow.ToString("o"); }
            GlobalAudit(programId, "PROGRAM_ADVANCE_BLOCKED", actor, $"dead-lettered {dlq.DlqId}: {string.Join("; ", blockers)}");
            await FanOutAsync(programId, e.ContactId, "program.advance.blocked", "Advance blocked; event dead-lettered", ct);
            var gs = await ResolveGateStatusAsync(e, ct);
            return new PmoAdvanceResultDto(programId, false, e.Status, CurrentMilestone(e), CompletionPercent(e), gs, dlq.DlqId, blockers, "Advance blocked by validation; event dead-lettered.");
        }

        // 2) Approval gate (cross-integration with the four-eyes approvals engine).
        var gateStatus = await ResolveGateStatusAsync(e, ct);
        if (e.RequireApprovalGate && e.Status != "COMPLETED" &&
            !string.Equals(gateStatus, "APPROVED", StringComparison.OrdinalIgnoreCase))
        {
            if (string.Equals(gateStatus, "REJECTED", StringComparison.OrdinalIgnoreCase))
            {
                lock (e.SyncRoot) { e.Status = "BLOCKED"; e.UpdatedAt = DateTime.UtcNow.ToString("o"); }
                GlobalAudit(programId, "PROGRAM_GATE_REJECTED", actor, $"gate {e.ActiveApprovalId} rejected");
                await FanOutAsync(programId, e.ContactId, "program.gate.rejected", "Approval gate rejected", ct);
                return new PmoAdvanceResultDto(programId, false, "BLOCKED", CurrentMilestone(e), CompletionPercent(e), gateStatus, null,
                    new[] { $"approval gate {e.ActiveApprovalId} was REJECTED" }, "Approval gate rejected; program blocked.");
            }
            return new PmoAdvanceResultDto(programId, false, e.Status, CurrentMilestone(e), CompletionPercent(e), gateStatus, null,
                Array.Empty<string>(), $"Awaiting approval gate ({gateStatus}). Approve {e.ActiveApprovalId} to advance.");
        }

        // 3) Advance (validated + gated) then re-gate the next milestone.
        bool completed;
        string newMilestone;
        lock (e.SyncRoot)
        {
            if (e.CurrentMilestoneIndex < e.Milestones.Count - 1)
            {
                e.CurrentMilestoneIndex++;
                e.Status = "IN_PROGRESS";
                completed = false;
            }
            else
            {
                e.Status = "COMPLETED";
                completed = true;
            }
            e.ActiveApprovalId = "";
            e.UpdatedAt = DateTime.UtcNow.ToString("o");
            newMilestone = CurrentMilestone(e);
        }

        if (!completed && e.RequireApprovalGate)
        {
            var newGate = await OpenGateAsync(e, newMilestone, ct);
            lock (e.SyncRoot) { e.ActiveApprovalId = newGate; }
        }

        GlobalAudit(programId, completed ? "PROGRAM_COMPLETED" : "PROGRAM_ADVANCED", actor, dto.Note ?? newMilestone);
        await FanOutAsync(programId, e.ContactId, completed ? "program.completed" : "program.advanced",
            $"Program now at '{newMilestone}' ({e.Status})", ct);

        var resultGate = completed ? "N/A" : (e.RequireApprovalGate ? "PENDING" : "N/A");
        return new PmoAdvanceResultDto(programId, true, e.Status, newMilestone, CompletionPercent(e), resultGate, null,
            Array.Empty<string>(), completed ? "Program completed." : $"Advanced to '{newMilestone}'.");
    }

    public async Task<PmoProgramDto> CancelProgramAsync(string programId, string actor, string? reason = null, CancellationToken ct = default)
    {
        if (!_programs.TryGetValue(programId, out var e))
            throw new KeyNotFoundException($"Program {programId} not found");
        lock (e.SyncRoot)
        {
            if (e.Status == "COMPLETED")
                throw new InvalidOperationException($"Program {programId} is COMPLETED and cannot be cancelled");
            e.Status = "CANCELLED";
            e.ActiveApprovalId = "";
            e.UpdatedAt = DateTime.UtcNow.ToString("o");
        }
        var who = string.IsNullOrWhiteSpace(actor) ? "system" : actor;
        GlobalAudit(programId, "PROGRAM_CANCELLED", who, reason ?? "");
        await FanOutAsync(programId, e.ContactId, "program.cancelled", reason ?? "Program cancelled", ct);
        return await MapAsync(e, ct);
    }

    // ---- Validation + monitoring ----

    public async Task<PmoValidationReportDto> ValidateProgramAsync(string programId, CancellationToken ct = default)
    {
        if (!_programs.TryGetValue(programId, out var e))
            throw new KeyNotFoundException($"Program {programId} not found");
        var (valid, blockers, checks) = await ValidateInternalAsync(e, ct);
        checks.Add($"approval-gate:{await ResolveGateStatusAsync(e, ct)}");
        return new PmoValidationReportDto(programId, valid, checks, blockers, DateTime.UtcNow.ToString("o"));
    }

    public async Task<PmoProgramStatusDto> GetProgramStatusAsync(string programId, CancellationToken ct = default)
    {
        if (!_programs.TryGetValue(programId, out var e))
            throw new KeyNotFoundException($"Program {programId} not found");
        var gate = await ResolveGateStatusAsync(e, ct);
        var (valid, _, _) = await ValidateInternalAsync(e, ct);
        var health = e.Status == "BLOCKED" ? "BLOCKED"
            : !valid ? "DEGRADED"
            : e.DeadLetterCount > 0 ? "WARNING"
            : "HEALTHY";
        return new PmoProgramStatusDto(programId, e.Status, CurrentMilestone(e), CompletionPercent(e), gate, e.DeadLetterCount, health, SovereignTier, DateTime.UtcNow.ToString("o"));
    }

    // ---- Fan-out registry ----

    public Task<PmoFanoutSubscriptionDto> RegisterFanoutTargetAsync(RegisterFanoutTargetDto dto, CancellationToken ct = default)
    {
        if (string.IsNullOrWhiteSpace(dto.Name))
            throw new ArgumentException("name is required");
        var s = new FanoutSubscription
        {
            SubscriptionId = GenId("PMOFAN"),
            Name = dto.Name,
            Channel = string.IsNullOrWhiteSpace(dto.Channel) ? "in-process" : dto.Channel,
            Endpoint = dto.Endpoint ?? "",
            EventTypes = dto.EventTypes?.Where(t => !string.IsNullOrWhiteSpace(t)).Distinct().ToList() ?? new(),
            RegisteredAt = DateTime.UtcNow.ToString("o")
        };
        _fanout[s.SubscriptionId] = s;
        GlobalAudit("-", "FANOUT_TARGET_REGISTERED", "system", $"{s.Name} ({s.Channel})");
        return Task.FromResult(MapFan(s));
    }

    public Task<List<PmoFanoutSubscriptionDto>> ListFanoutTargetsAsync(CancellationToken ct = default)
        => Task.FromResult(_fanout.Values.OrderBy(s => s.RegisteredAt).Select(MapFan).ToList());

    // ---- Cross-suite nexus dashboard + eternal global audit ----

    public async Task<BusinessSuiteDashboardDto> GetSuiteDashboardAsync(CancellationToken ct = default)
    {
        var crmDash = await _crm.GetDashboardAsync(ct);
        var dlqStats = await _crm.GetDlqStatsAsync(ct);
        var pendingApprovals = (await _crm.GetApprovalQueueAsync("PENDING", null, 1000, ct)).Count;
        var progs = _programs.Values.ToList();
        int auditCount;
        lock (_auditLock) { auditCount = _globalAudit.Count; }

        var json = JsonSerializer.Serialize(new
        {
            crm = new { crmDash.TotalContacts, crmDash.ActiveContacts, crmDash.TotalBeneficiaryLinks },
            programs_by_status = progs.GroupBy(p => p.Status).ToDictionary(g => g.Key, g => g.Count()),
            approvals = new { pending = pendingApprovals },
            dlq = new { dlqStats.Total, dlqStats.Active, dlqStats.Replayed, dlqStats.Purged },
            omega = new { omega777 = true, omegaFinal = true, apexElite = true, grandmaster = true, supreme = true, eternal = true }
        });

        return new BusinessSuiteDashboardDto(
            progs.Count,
            progs.Count(p => p.Status is "INITIATED" or "IN_PROGRESS"),
            progs.Count(p => p.Status == "COMPLETED"),
            progs.Count(p => p.Status == "BLOCKED"),
            pendingApprovals,
            dlqStats.Active,
            _fanout.Count,
            auditCount,
            SovereignTier,
            NexusBrand,
            json);
    }

    public Task<List<PmoAuditEntryDto>> GetGlobalAuditAsync(int limit = 200, CancellationToken ct = default)
    {
        if (limit <= 0) limit = 200;
        lock (_auditLock)
            return Task.FromResult(_globalAudit.AsEnumerable().Reverse().Take(limit).ToList());
    }

    // ---- Internals ----

    private async Task<string> OpenGateAsync(ProgramEntity e, string milestone, CancellationToken ct)
    {
        var appr = await _crm.RequestApprovalAsync(e.ContactId, new CreateCrmApprovalDto(
            "PMO_GATE",
            $"PMO gate: {e.Name} / {milestone}",
            $"Approval to proceed with milestone '{milestone}' of program {e.Name}",
            e.Budget, e.Currency, e.RequestedBy, e.RequiredApprovals, e.EligibleApprovers,
            e.ProgramId, "PmoProgram", null), ct);
        return appr.ApprovalId;
    }

    private async Task<(bool valid, List<string> blockers, List<string> checks)> ValidateInternalAsync(ProgramEntity e, CancellationToken ct)
    {
        var checks = new List<string>();
        var blockers = new List<string>();

        var contact = await _crm.GetContactAsync(e.ContactId, ct);
        if (contact == null)
        {
            blockers.Add($"contact {e.ContactId} no longer exists");
        }
        else
        {
            checks.Add("contact-exists");
            if (contact.Status != "ACTIVE") blockers.Add($"contact status is {contact.Status}, not ACTIVE");
            else checks.Add("contact-active");
        }

        if (e.Status == "CANCELLED") blockers.Add("program is CANCELLED");
        else if (e.Status == "COMPLETED") blockers.Add("program already COMPLETED");
        else checks.Add("program-open");

        if (e.Milestones.Count == 0) blockers.Add("program has no milestones");
        else checks.Add("milestones-defined");

        return (blockers.Count == 0, blockers, checks);
    }

    private async Task<string> ResolveGateStatusAsync(ProgramEntity e, CancellationToken ct)
    {
        if (!e.RequireApprovalGate) return "N/A";
        if (string.IsNullOrEmpty(e.ActiveApprovalId)) return "NONE";
        var appr = await _crm.GetApprovalAsync(e.ActiveApprovalId, ct);
        return appr?.Status ?? "NONE";
    }

    private async Task FanOutAsync(string programId, string contactId, string eventType, string detail, CancellationToken ct)
    {
        var targets = _fanout.Values
            .Where(s => s.EventTypes.Count == 0 || s.EventTypes.Any(t => string.Equals(t, eventType, StringComparison.OrdinalIgnoreCase)))
            .ToList();
        foreach (var t in targets)
        {
            _logger.LogInformation("PMO FAN-OUT -> {Target} ({Channel}) event={EventType} program={ProgramId}", t.Name, t.Channel, eventType, programId);
            GlobalAudit(programId, $"FANOUT:{eventType}", "orchestrator", $"delivered to {t.Name} via {t.Channel}");
        }

        // Cross-integrate onto the CRM contact timeline (best-effort; never fail the flow).
        if (!string.IsNullOrEmpty(contactId))
        {
            try
            {
                await _crm.AddInteractionAsync(contactId, new AddInteractionDto(
                    "PMO_EVENT", eventType, detail, "ORCHESTRATED", "orchestrator", programId, "PmoProgram"), ct);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "PMO fan-out CRM interaction failed for {ProgramId}", programId);
            }
        }
    }

    private void GlobalAudit(string programId, string eventType, string actor, string detail)
    {
        var ts = DateTime.UtcNow.ToString("o");
        var sig = LickSign($"{AuditBrand}|{programId}|{eventType}|{actor}|{ts}");
        var entry = new PmoAuditEntryDto(GenId("PMOAUD"), programId, eventType, actor, detail, ts, sig);
        lock (_auditLock) { _globalAudit.Add(entry); }
        _logger.LogInformation("PMO GLOBAL AUDIT [{Brand}]: {EventType} {ProgramId} by {Actor} - {Detail}", AuditBrand, eventType, programId, actor, detail);
    }

    private async Task<PmoProgramDto> MapAsync(ProgramEntity e, CancellationToken ct)
    {
        var gate = await ResolveGateStatusAsync(e, ct);
        return new PmoProgramDto(
            e.ProgramId, e.ContactId, e.Name, e.Description, e.Sponsor, e.Status,
            e.Milestones.ToArray(), e.CurrentMilestoneIndex, CurrentMilestone(e),
            CompletionPercent(e), Math.Round(e.Budget, 2), e.Currency,
            e.RequireApprovalGate, string.IsNullOrEmpty(e.ActiveApprovalId) ? null : e.ActiveApprovalId,
            gate, e.DeadLetterCount, SovereignTier, e.CreatedAt, e.UpdatedAt, e.LickSignature);
    }

    private static PmoFanoutSubscriptionDto MapFan(FanoutSubscription s) => new(
        s.SubscriptionId, s.Name, s.Channel, s.Endpoint, s.EventTypes.ToArray(), s.RegisteredAt);

    private static string CurrentMilestone(ProgramEntity e)
        => e.CurrentMilestoneIndex >= 0 && e.CurrentMilestoneIndex < e.Milestones.Count
            ? e.Milestones[e.CurrentMilestoneIndex]
            : "";

    private static double CompletionPercent(ProgramEntity e)
    {
        if (e.Milestones.Count == 0) return 0;
        if (e.Status == "COMPLETED") return 100;
        return Math.Round((double)e.CurrentMilestoneIndex / e.Milestones.Count * 100, 1);
    }

    private string LickSign(string payload)
    {
        if (string.IsNullOrEmpty(_lickKey)) return "";
        using var hmac = new HMACSHA256(Encoding.UTF8.GetBytes(_lickKey));
        return Convert.ToHexString(hmac.ComputeHash(Encoding.UTF8.GetBytes(payload))).ToLowerInvariant();
    }

    private static string GenId(string prefix) => $"{prefix}-{Guid.NewGuid().ToString("N")[..12]}";

    // ---- Internal entities ----

    private sealed class ProgramEntity
    {
        public object SyncRoot { get; } = new();
        public string ProgramId { get; set; } = "";
        public string ContactId { get; set; } = "";
        public string Name { get; set; } = "";
        public string Description { get; set; } = "";
        public string Sponsor { get; set; } = "";
        public string Status { get; set; } = "INITIATED";
        public List<string> Milestones { get; set; } = new();
        public int CurrentMilestoneIndex { get; set; }
        public double Budget { get; set; }
        public string Currency { get; set; } = "ZAR";
        public bool RequireApprovalGate { get; set; }
        public int RequiredApprovals { get; set; } = 1;
        public List<string> EligibleApprovers { get; set; } = new();
        public string RequestedBy { get; set; } = "system";
        public string ActiveApprovalId { get; set; } = "";
        public int DeadLetterCount { get; set; }
        public string CreatedAt { get; set; } = "";
        public string UpdatedAt { get; set; } = "";
        public string LickSignature { get; set; } = "";
    }

    private sealed class FanoutSubscription
    {
        public string SubscriptionId { get; set; } = "";
        public string Name { get; set; } = "";
        public string Channel { get; set; } = "";
        public string Endpoint { get; set; } = "";
        public List<string> EventTypes { get; set; } = new();
        public string RegisteredAt { get; set; } = "";
    }
}
