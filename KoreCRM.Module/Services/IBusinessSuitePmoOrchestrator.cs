namespace KoreCRM.Module.Services;

/// <summary>
/// Business Suite PMO orchestrator — master nexus that cross-integrates CRM, the
/// four-eyes approval gate, and the dead-letter queue into a single orchestrated,
/// validated, monitored, fanned-out program workflow with an apex-elite grandmaster
/// supreme eternal global audit trail (LICK-signed).
/// </summary>
public interface IBusinessSuitePmoOrchestrator
{
    // Program lifecycle (orchestrated + gated + validated)
    Task<PmoProgramDto> LaunchProgramAsync(LaunchProgramDto dto, CancellationToken ct = default);
    Task<PmoProgramDto?> GetProgramAsync(string programId, CancellationToken ct = default);
    Task<List<PmoProgramDto>> ListProgramsAsync(string? status = null, string? contactId = null, int limit = 100, CancellationToken ct = default);
    Task<PmoAdvanceResultDto> AdvanceProgramAsync(string programId, AdvanceProgramDto dto, CancellationToken ct = default);
    Task<PmoProgramDto> CancelProgramAsync(string programId, string actor, string? reason = null, CancellationToken ct = default);

    // Validation + monitoring
    Task<PmoValidationReportDto> ValidateProgramAsync(string programId, CancellationToken ct = default);
    Task<PmoProgramStatusDto> GetProgramStatusAsync(string programId, CancellationToken ct = default);

    // Fan-out registry
    Task<PmoFanoutSubscriptionDto> RegisterFanoutTargetAsync(RegisterFanoutTargetDto dto, CancellationToken ct = default);
    Task<List<PmoFanoutSubscriptionDto>> ListFanoutTargetsAsync(CancellationToken ct = default);

    // Cross-suite nexus dashboard + eternal global audit
    Task<BusinessSuiteDashboardDto> GetSuiteDashboardAsync(CancellationToken ct = default);
    Task<List<PmoAuditEntryDto>> GetGlobalAuditAsync(int limit = 200, CancellationToken ct = default);
}

// --- DTOs ---

public record LaunchProgramDto(
    string ContactId, string Name, string Description, string Sponsor,
    List<string>? Milestones, bool RequireApprovalGate, int RequiredApprovals,
    List<string>? EligibleApprovers, double Budget, string Currency, string RequestedBy
);

public record AdvanceProgramDto(string Actor, string? Note);

public record RegisterFanoutTargetDto(string Name, string Channel, string Endpoint, List<string>? EventTypes);

public record PmoProgramDto(
    string ProgramId, string ContactId, string Name, string Description, string Sponsor,
    string Status, IReadOnlyList<string> Milestones, int CurrentMilestoneIndex,
    string CurrentMilestone, double CompletionPercent, double Budget, string Currency,
    bool RequireApprovalGate, string? ActiveApprovalId, string ApprovalGateStatus,
    int DeadLetterCount, string SovereignTier, string CreatedAt, string UpdatedAt,
    string LickSignature
);

public record PmoAdvanceResultDto(
    string ProgramId, bool Advanced, string Status, string CurrentMilestone,
    double CompletionPercent, string GateStatus, string? DeadLetterId,
    IReadOnlyList<string> ValidationBlockers, string Message
);

public record PmoValidationReportDto(
    string ProgramId, bool IsValid, IReadOnlyList<string> Checks,
    IReadOnlyList<string> Blockers, string ValidatedAt
);

public record PmoProgramStatusDto(
    string ProgramId, string Status, string CurrentMilestone, double CompletionPercent,
    string GateStatus, int DeadLetterCount, string Health, string SovereignTier, string CheckedAt
);

public record PmoFanoutSubscriptionDto(
    string SubscriptionId, string Name, string Channel, string Endpoint,
    IReadOnlyList<string> EventTypes, string RegisteredAt
);

public record BusinessSuiteDashboardDto(
    int TotalPrograms, int ActivePrograms, int CompletedPrograms, int BlockedPrograms,
    int PendingApprovals, int ActiveDeadLetters, int FanoutTargets, int GlobalAuditEntries,
    string SovereignTier, string Nexus, string JsonData
);

public record PmoAuditEntryDto(
    string AuditId, string ProgramId, string EventType, string Actor,
    string Detail, string Timestamp, string LickSignature
);
