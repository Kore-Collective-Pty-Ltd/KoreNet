using System.Text.Json;
using KoreNet.Cases.Core.Entities;
using KoreNet.Cases.Core.Enums;
using KoreNet.Cases.Core.Interfaces;
using Microsoft.Extensions.Logging;

namespace KoreNet.Cases.Application.Services;

public interface ICaseManagementService
{
    Task<Case> CreateCaseAsync(Guid tenantId, CaseType caseType, CaseSeverity severity, string owner, DateTime? slaDueAt, string evidenceJson, Guid? transactionId, string actor, CancellationToken ct = default);
    Task<Case?> GetCaseAsync(Guid caseId, CancellationToken ct = default);
    Task<IReadOnlyList<Case>> SearchCasesAsync(CaseType? caseType, CaseStatus? status, CaseSeverity? severity, int limit, int offset, CancellationToken ct = default);
    Task EscalateBankPostingAsync(Guid caseId, Guid tenantId, string actor, CancellationToken ct = default);
}

public sealed class CaseManagementService : ICaseManagementService
{
    private readonly ICaseRepository _caseRepo;
    private readonly ICaseEventRepository _eventRepo;
    private readonly ILogger<CaseManagementService> _logger;

    public CaseManagementService(ICaseRepository caseRepo, ICaseEventRepository eventRepo, ILogger<CaseManagementService> logger)
    {
        _caseRepo = caseRepo;
        _eventRepo = eventRepo;
        _logger = logger;
    }

    public async Task<Case> CreateCaseAsync(Guid tenantId, CaseType caseType, CaseSeverity severity,
        string owner, DateTime? slaDueAt, string evidenceJson, Guid? transactionId, string actor, CancellationToken ct = default)
    {
        var c = Case.Create(tenantId, caseType, severity, owner, slaDueAt, evidenceJson, transactionId, actor);
        await _caseRepo.AddAsync(c, ct);

        await _eventRepo.AddAsync(CaseEvent.Create(tenantId, c.Id, CaseEventType.Created,
            JsonSerializer.Serialize(new { caseType = caseType.ToString(), severity = severity.ToString(), owner, transactionId }),
            null, actor), ct);

        _logger.LogInformation("Case {CaseId} created: type={Type}, severity={Severity}", c.Id, caseType, severity);
        return c;
    }

    public async Task<Case?> GetCaseAsync(Guid caseId, CancellationToken ct = default)
        => await _caseRepo.GetByIdAsync(caseId, ct);

    public async Task<IReadOnlyList<Case>> SearchCasesAsync(CaseType? caseType, CaseStatus? status,
        CaseSeverity? severity, int limit, int offset, CancellationToken ct = default)
        => await _caseRepo.SearchAsync(caseType, status, severity, limit, offset, ct);

    public async Task EscalateBankPostingAsync(Guid caseId, Guid tenantId, string actor, CancellationToken ct = default)
    {
        var c = await _caseRepo.GetByIdAsync(caseId, ct)
            ?? throw new InvalidOperationException($"Case {caseId} not found");

        c.Escalate(actor);
        await _caseRepo.UpdateAsync(c, ct);

        await _eventRepo.AddAsync(CaseEvent.Create(tenantId, caseId, CaseEventType.BankPostingEscalated,
            JsonSerializer.Serialize(new { escalated_by = actor, escalated_at = DateTime.UtcNow }),
            null, actor), ct);

        _logger.LogInformation("Case {CaseId} escalated for bank posting by {Actor}", caseId, actor);
    }
}
