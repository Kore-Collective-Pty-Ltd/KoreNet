using System;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Microsoft.EntityFrameworkCore;
using Common.Fabric.Audit;
using Common.Fabric.Services;
using Fabric.Data.Data;
using Fabric.Data.Entities.SettlementAuthority;

namespace Fabric.Data.Services.SettlementAuthority
{
    public interface IRegulatorAutoSubmissionService
    {
        Task<SubmissionResult> SubmitToRegulatorAsync(SubmissionInput input, CancellationToken ct = default);
        Task<SubmissionResult> SubmitToRegulatorAsync(SubmissionRequest request, CancellationToken ct = default);
        Task<SubmissionResult> SubmitPackAsync(string packId, CancellationToken ct = default);
        Task<SubmissionResult> ApproveSubmissionAsync(string caseId, string approver, CancellationToken ct = default);
        Task<List<SettlementAuthorityRegulatorCaseEntity>> GetPendingCasesAsync(CancellationToken ct = default);
        Task<List<SettlementAuthorityRegulatorCaseEntity>> GetCasesByRegulatorAsync(string regulator, CancellationToken ct = default);
        Task ProcessAutoSubmissionsAsync(CancellationToken ct = default);
        Task<RASSummary> GetServiceSummaryAsync(CancellationToken ct = default);
        Task<SubmissionResult> ProcessAutoSubmissionAsync(string eventId, CancellationToken ct = default);
        Task<SubmissionResult> ProcessAutoSubmissionAsync(Guid eventId, CancellationToken ct = default);
        Task<SubmissionResult> ApproveManualSubmissionAsync(string caseId, string approver, CancellationToken ct = default);
        Task<SubmissionResult> ApproveManualSubmissionAsync(Guid caseId, string approver, string? reason, CancellationToken ct = default);
        Task<SubmissionResult> ApproveManualSubmissionAsync(string caseId, string approver, string? reason, CancellationToken ct = default);
        Task<List<SettlementAuthorityRegulatorCaseEntity>> GetPendingSubmissionsAsync(CancellationToken ct = default);
        Task<List<SettlementAuthorityRegulatorCaseEntity>> GetSubmittedCasesAsync(string? regulator, CancellationToken ct = default);
        Task<SubmissionPolicySummary> GetSubmissionPolicySummaryAsync(CancellationToken ct = default);
        Task<int> ProcessAutoSubmissionQueueAsync(CancellationToken ct = default);
    }

    public class RegulatorAutoSubmissionService : IRegulatorAutoSubmissionService
    {
        private readonly ILogger<RegulatorAutoSubmissionService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IKoreIdService _koreIdService;
        private readonly FabricDbContext _dbContext;

        public enum SubmissionPolicy { OFF, MANUAL_APPROVAL, AUTO_ON_T_PLUS_1, AUTO_ON_NARRATIVE_LIE }

        private static readonly Dictionary<string, SubmissionPolicy> RegulatorPolicies = new()
        {
            ["SARB"] = SubmissionPolicy.AUTO_ON_T_PLUS_1,
            ["FSCA"] = SubmissionPolicy.MANUAL_APPROVAL,
            ["FED"] = SubmissionPolicy.MANUAL_APPROVAL,
            ["ECB"] = SubmissionPolicy.AUTO_ON_T_PLUS_1,
            ["BAFIN"] = SubmissionPolicy.MANUAL_APPROVAL,
            ["FCA"] = SubmissionPolicy.AUTO_ON_T_PLUS_1
        };

        public RegulatorAutoSubmissionService(ILogger<RegulatorAutoSubmissionService> logger, IAuditTrail auditTrail, IKoreIdService koreIdService, FabricDbContext dbContext)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _koreIdService = koreIdService;
            _dbContext = dbContext;
        }

        public async Task<SubmissionResult> SubmitToRegulatorAsync(SubmissionInput input, CancellationToken ct = default)
        {
            var operationId = $"RAS-{DateTime.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}"[..32];
            _logger.LogInformation("RAS_V7.7.7: Submitting to regulator - PackId={PackId}, Regulator={Regulator}", input.PackId, input.Regulator);

            try
            {
                var regulator = input.Regulator?.ToUpperInvariant() ?? "SARB";
                var policy = RegulatorPolicies.GetValueOrDefault(regulator, SubmissionPolicy.MANUAL_APPROVAL);

                var pack = await _dbContext.SettlementAuthorityEvidencePacks.FirstOrDefaultAsync(p => p.PackId == input.PackId, ct);
                if (pack == null) return new SubmissionResult { OperationId = operationId, Success = false, Error = $"Evidence pack not found: {input.PackId}" };

                var regulatorCase = new SettlementAuthorityRegulatorCaseEntity
                {
                    CaseId = new Guid(RandomNumberGenerator.GetBytes(16)).ToString(),
                    EvidencePackId = pack.PackId,
                    EventId = pack.EventId,
                    KoreId = pack.KoreId,
                    UETR = pack.UETR,
                    Regulator = regulator,
                    Jurisdiction = pack.Jurisdiction ?? "UNKNOWN",
                    CaseStatus = policy == SubmissionPolicy.MANUAL_APPROVAL ? "PENDING_APPROVAL" : "SUBMITTED",
                    SubmissionMode = policy.ToString(),
                    Amount = pack.Amount,
                    Currency = pack.Currency,
                    BankName = pack.BankName,
                    SubmittedAt = policy != SubmissionPolicy.MANUAL_APPROVAL ? DateTime.UtcNow : null,
                    CreatedAt = DateTime.UtcNow,
                    CreatedBy = "RAS_V7.7.7"
                };
                regulatorCase.CaseHash = ComputeHash($"{regulatorCase.CaseId}|{regulatorCase.EvidencePackId}|{regulatorCase.Regulator}|{DateTime.UtcNow:O}");

                _dbContext.SettlementAuthorityRegulatorCases.Add(regulatorCase);

                if (policy != SubmissionPolicy.MANUAL_APPROVAL)
                {
                    pack.IsSubmitted = true;
                    pack.SubmittedAt = DateTime.UtcNow;
                    pack.SubmissionReference = $"AUTO-{regulator}-{DateTime.UtcNow:yyyyMMddHHmmss}";
                    pack.PackStatus = "SUBMITTED";
                    pack.UpdatedAt = DateTime.UtcNow;
                }

                await _dbContext.SaveChangesAsync(ct);
                await _auditTrail.LogAsync("RAS_Submission", new { operationId, caseId = regulatorCase.CaseId, regulator, policy = policy.ToString(), timestamp = DateTime.UtcNow });

                return new SubmissionResult
                {
                    OperationId = operationId,
                    CaseId = regulatorCase.CaseId,
                    Success = true,
                    Regulator = regulator,
                    Status = regulatorCase.CaseStatus,
                    RequiresApproval = policy == SubmissionPolicy.MANUAL_APPROVAL,
                    Policy = policy.ToString()
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "RAS_V7.7.7: Failed to submit to regulator");
                return new SubmissionResult { OperationId = operationId, Success = false, Error = ex.Message };
            }
        }

        public async Task<SubmissionResult> SubmitPackAsync(string packId, CancellationToken ct = default)
        {
            var pack = await _dbContext.SettlementAuthorityEvidencePacks.FirstOrDefaultAsync(p => p.PackId == packId, ct);
            if (pack == null) return new SubmissionResult { Success = false, Error = $"Pack not found: {packId}" };
            return await SubmitToRegulatorAsync(new SubmissionInput { PackId = packId, Regulator = pack.TargetRegulator }, ct);
        }

        public async Task<SubmissionResult> ApproveSubmissionAsync(string caseId, string approver, CancellationToken ct = default)
        {
            var operationId = $"RAS-APPROVE-{DateTime.UtcNow:yyyyMMddHHmmss}";
            try
            {
                var regulatorCase = await _dbContext.SettlementAuthorityRegulatorCases.FirstOrDefaultAsync(c => c.CaseId == caseId, ct);
                if (regulatorCase == null) return new SubmissionResult { OperationId = operationId, Success = false, Error = $"Case not found: {caseId}" };

                if (regulatorCase.CaseStatus != "PENDING_APPROVAL")
                    return new SubmissionResult { OperationId = operationId, CaseId = caseId, Success = true, Message = $"Case already in status: {regulatorCase.CaseStatus}" };

                regulatorCase.CaseStatus = "SUBMITTED";
                regulatorCase.SubmissionReference = $"APPROVED-{approver}-{DateTime.UtcNow:yyyyMMddHHmmss}";
                regulatorCase.SubmittedAt = DateTime.UtcNow;
                regulatorCase.UpdatedAt = DateTime.UtcNow;

                var pack = await _dbContext.SettlementAuthorityEvidencePacks.FirstOrDefaultAsync(p => p.PackId == regulatorCase.EvidencePackId, ct);
                if (pack != null)
                {
                    pack.IsSubmitted = true;
                    pack.SubmittedAt = DateTime.UtcNow;
                    pack.SubmissionReference = $"APPROVED-{approver}-{DateTime.UtcNow:yyyyMMddHHmmss}";
                    pack.PackStatus = "SUBMITTED";
                    pack.UpdatedAt = DateTime.UtcNow;
                }

                await _dbContext.SaveChangesAsync(ct);
                await _auditTrail.LogAsync("RAS_Approved", new { operationId, caseId, approver, timestamp = DateTime.UtcNow });

                return new SubmissionResult { OperationId = operationId, CaseId = caseId, Success = true, Status = "SUBMITTED", Message = $"Approved by {approver}" };
            }
            catch (Exception ex) { return new SubmissionResult { OperationId = operationId, Success = false, Error = ex.Message }; }
        }

        public async Task<List<SettlementAuthorityRegulatorCaseEntity>> GetPendingCasesAsync(CancellationToken ct = default)
        {
            return await _dbContext.SettlementAuthorityRegulatorCases.Where(c => c.CaseStatus == "PENDING_APPROVAL").OrderBy(c => c.CreatedAt).ToListAsync(ct);
        }

        public async Task<List<SettlementAuthorityRegulatorCaseEntity>> GetCasesByRegulatorAsync(string regulator, CancellationToken ct = default)
        {
            return await _dbContext.SettlementAuthorityRegulatorCases.Where(c => c.Regulator == regulator).OrderByDescending(c => c.CreatedAt).ToListAsync(ct);
        }

        public async Task ProcessAutoSubmissionsAsync(CancellationToken ct = default)
        {
            _logger.LogInformation("RAS_V7.7.7: Processing auto-submissions");
            try
            {
                var now = DateTime.UtcNow;
                var tPlus1Threshold = now.AddDays(-1);

                var eligiblePacks = await _dbContext.SettlementAuthorityEvidencePacks.Where(p => !p.IsSubmitted && p.GeneratedAt < tPlus1Threshold).ToListAsync(ct);

                foreach (var pack in eligiblePacks)
                {
                    var policy = RegulatorPolicies.GetValueOrDefault(pack.TargetRegulator ?? "SARB", SubmissionPolicy.MANUAL_APPROVAL);
                    if (policy == SubmissionPolicy.AUTO_ON_T_PLUS_1)
                    {
                        await SubmitToRegulatorAsync(new SubmissionInput { PackId = pack.PackId, Regulator = pack.TargetRegulator }, ct);
                    }
                }

                var narrativeLieCases = await _dbContext.SettlementAuthorityLedgerExposures.Where(e => e.IsExposureActive && e.NarrativeContradictionIndex >= 0.5m).Select(e => e.EventId).Distinct().ToListAsync(ct);

                foreach (var eventId in narrativeLieCases)
                {
                    var packs = await _dbContext.SettlementAuthorityEvidencePacks.Where(p => p.EventId == eventId && !p.IsSubmitted).ToListAsync(ct);
                    foreach (var pack in packs)
                    {
                        var policy = RegulatorPolicies.GetValueOrDefault(pack.TargetRegulator ?? "SARB", SubmissionPolicy.MANUAL_APPROVAL);
                        if (policy == SubmissionPolicy.AUTO_ON_NARRATIVE_LIE || policy == SubmissionPolicy.AUTO_ON_T_PLUS_1)
                        {
                            await SubmitToRegulatorAsync(new SubmissionInput { PackId = pack.PackId, Regulator = pack.TargetRegulator }, ct);
                        }
                    }
                }

                await _auditTrail.LogAsync("RAS_AutoProcessing", new { eligiblePacks = eligiblePacks.Count, narrativeLieCases = narrativeLieCases.Count, timestamp = now });
            }
            catch (Exception ex) { _logger.LogError(ex, "RAS_V7.7.7: Failed to process auto-submissions"); }
        }

        public async Task<RASSummary> GetServiceSummaryAsync(CancellationToken ct = default)
        {
            try
            {
                var cases = await _dbContext.SettlementAuthorityRegulatorCases.ToListAsync(ct);
                return new RASSummary
                {
                    GeneratedAt = DateTime.UtcNow,
                    TotalCases = cases.Count,
                    PendingApproval = cases.Count(c => c.CaseStatus == "PENDING_APPROVAL"),
                    Submitted = cases.Count(c => c.CaseStatus == "SUBMITTED"),
                    Acknowledged = cases.Count(c => c.CaseStatus == "ACKNOWLEDGED"),
                    RegulatorBreakdown = cases.GroupBy(c => c.Regulator).ToDictionary(g => g.Key, g => g.Count()),
                    PolicyBreakdown = cases.GroupBy(c => c.SubmissionMode).ToDictionary(g => g.Key ?? "UNKNOWN", g => g.Count()),
                    TotalAmount = cases.Sum(c => c.Amount ?? 0)
                };
            }
            catch (Exception ex) { return new RASSummary { Error = ex.Message }; }
        }

        public async Task<SubmissionResult> SubmitToRegulatorAsync(SubmissionRequest request, CancellationToken ct = default)
        {
            return await SubmitToRegulatorAsync(new SubmissionInput
            {
                PackId = request.EvidencePackId,
                Regulator = request.TargetRegulator
            }, ct);
        }

        public async Task<SubmissionResult> ProcessAutoSubmissionAsync(string eventId, CancellationToken ct = default)
        {
            var operationId = $"RAS-AUTO-{DateTime.UtcNow:yyyyMMddHHmmss}";
            try
            {
                var packs = await _dbContext.SettlementAuthorityEvidencePacks.Where(p => p.EventId == eventId && !p.IsSubmitted).ToListAsync(ct);
                if (!packs.Any()) return new SubmissionResult { OperationId = operationId, Success = true, Message = $"No pending packs for event: {eventId}" };

                var pack = packs.First();
                return await SubmitToRegulatorAsync(new SubmissionInput { PackId = pack.PackId, Regulator = pack.TargetRegulator }, ct);
            }
            catch (Exception ex) { return new SubmissionResult { OperationId = operationId, Success = false, Error = ex.Message }; }
        }

        public async Task<SubmissionResult> ApproveManualSubmissionAsync(string caseId, string approver, CancellationToken ct = default)
        {
            return await ApproveSubmissionAsync(caseId, approver, ct);
        }

        public async Task<SubmissionResult> ApproveManualSubmissionAsync(string caseId, string approver, string? reason, CancellationToken ct = default)
        {
            var operationId = $"RAS-APPROVE-{DateTime.UtcNow:yyyyMMddHHmmss}";
            try
            {
                var caseEntity = await _dbContext.SettlementAuthorityRegulatorCases.FirstOrDefaultAsync(c => c.CaseId == caseId, ct);
                if (caseEntity == null) return new SubmissionResult { OperationId = operationId, Success = false, Error = $"Case not found: {caseId}" };

                caseEntity.CaseStatus = "APPROVED";
                caseEntity.UpdatedAt = DateTime.UtcNow;
                await _dbContext.SaveChangesAsync(ct);

                await _auditTrail.LogAsync("RAS_ManualApproval", new { operationId, caseId, approver, reason, timestamp = DateTime.UtcNow });

                return new SubmissionResult { OperationId = operationId, CaseId = caseId, Success = true, Status = "APPROVED", Message = $"Manual submission approved by {approver}" };
            }
            catch (Exception ex) { return new SubmissionResult { OperationId = operationId, Success = false, Error = ex.Message }; }
        }

        public async Task<SubmissionResult> ProcessAutoSubmissionAsync(Guid eventId, CancellationToken ct = default)
        {
            return await ProcessAutoSubmissionAsync(eventId.ToString(), ct);
        }

        public async Task<SubmissionResult> ApproveManualSubmissionAsync(Guid caseId, string approver, string? reason, CancellationToken ct = default)
        {
            return await ApproveManualSubmissionAsync(caseId.ToString(), approver, reason, ct);
        }

        public async Task<List<SettlementAuthorityRegulatorCaseEntity>> GetPendingSubmissionsAsync(CancellationToken ct = default)
        {
            return await GetPendingCasesAsync(ct);
        }

        public async Task<List<SettlementAuthorityRegulatorCaseEntity>> GetSubmittedCasesAsync(string? regulator, CancellationToken ct = default)
        {
            var query = _dbContext.SettlementAuthorityRegulatorCases.Where(c => c.CaseStatus == "SUBMITTED");
            if (!string.IsNullOrEmpty(regulator))
                query = query.Where(c => c.Regulator == regulator);
            return await query.OrderByDescending(c => c.SubmittedAt).ToListAsync(ct);
        }

        public async Task<SubmissionPolicySummary> GetSubmissionPolicySummaryAsync(CancellationToken ct = default)
        {
            try
            {
                var cases = await _dbContext.SettlementAuthorityRegulatorCases.ToListAsync(ct);
                return new SubmissionPolicySummary
                {
                    GeneratedAt = DateTime.UtcNow,
                    TotalPolicies = RegulatorPolicies.Count,
                    AutoSubmissionEnabled = RegulatorPolicies.Count(p => p.Value == SubmissionPolicy.AUTO_ON_T_PLUS_1 || p.Value == SubmissionPolicy.AUTO_ON_NARRATIVE_LIE),
                    ManualApprovalRequired = RegulatorPolicies.Count(p => p.Value == SubmissionPolicy.MANUAL_APPROVAL),
                    PendingSubmissions = cases.Count(c => c.CaseStatus == "PENDING_APPROVAL"),
                    SubmittedCases = cases.Count(c => c.CaseStatus == "SUBMITTED"),
                    AcknowledgedCases = cases.Count(c => c.CaseStatus == "ACKNOWLEDGED"),
                    ResolvedCases = cases.Count(c => c.CaseStatus == "RESOLVED"),
                    PoliciesByRegulator = RegulatorPolicies.Select(p => new SubmissionPolicyItem { Category = p.Key, Count = cases.Count(c => c.Regulator == p.Key), AutoSubmissionEnabled = p.Value != SubmissionPolicy.MANUAL_APPROVAL && p.Value != SubmissionPolicy.OFF }).ToList(),
                    PoliciesByJurisdiction = new List<SubmissionPolicyItem>()
                };
            }
            catch (Exception ex) { return new SubmissionPolicySummary { Error = ex.Message }; }
        }

        public async Task<int> ProcessAutoSubmissionQueueAsync(CancellationToken ct = default)
        {
            _logger.LogInformation("RAS_V7.7.7: Processing auto-submission queue");
            try
            {
                await ProcessAutoSubmissionsAsync(ct);
                return await _dbContext.SettlementAuthorityRegulatorCases.CountAsync(c => c.CaseStatus == "SUBMITTED", ct);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "RAS_V7.7.7: Failed to process auto-submission queue");
                return 0;
            }
        }

        private string ComputeHash(string content) { using var sha256 = SHA256.Create(); return Convert.ToHexString(sha256.ComputeHash(Encoding.UTF8.GetBytes(content))); }
    }

    public class SubmissionInput { public string? PackId { get; set; } public string? Regulator { get; set; } }
    public class SubmissionResult { public string? OperationId { get; set; } public string? CaseId { get; set; } public bool Success { get; set; } public string? Regulator { get; set; } public string? Status { get; set; } public bool RequiresApproval { get; set; } public string? Policy { get; set; } public string? SubmissionReference { get; set; } public string? Message { get; set; } public string? Error { get; set; } }
    public class RASSummary { public DateTime GeneratedAt { get; set; } public int TotalCases { get; set; } public int PendingApproval { get; set; } public int Submitted { get; set; } public int Acknowledged { get; set; } public Dictionary<string, int> RegulatorBreakdown { get; set; } = new(); public Dictionary<string, int> PolicyBreakdown { get; set; } = new(); public decimal TotalAmount { get; set; } public string? Error { get; set; } }
}
