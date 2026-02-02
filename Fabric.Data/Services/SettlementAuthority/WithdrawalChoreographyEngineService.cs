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
    public interface IWithdrawalChoreographyEngineService
    {
        Task<WithdrawalPlanResult> CreateWithdrawalPlanAsync(WithdrawalPlanRequest request, CancellationToken ct = default);
        Task<WithdrawalExecutionResult> ExecuteWithdrawalPlanAsync(string planId, CancellationToken ct = default);
        Task<WithdrawalExecutionResult> ExecuteWithdrawalPlanAsync(Guid planId, CancellationToken ct = default);
        Task<WithdrawalStepResult> ExecuteWithdrawalStepAsync(string stepId, CancellationToken ct = default);
        Task<WithdrawalStepResult> ExecuteWithdrawalStepAsync(Guid stepId, CancellationToken ct = default);
        Task<WithdrawalPlanResult> AdaptToBlockAsync(string planId, string blockReason, CancellationToken ct = default);
        Task<WithdrawalPlanResult> AdaptToBlockAsync(Guid planId, string blockReason, CancellationToken ct = default);
        Task<List<SettlementAuthorityWithdrawalPlanEntity>> GetWithdrawalPlansAsync(string? status = null, CancellationToken ct = default);
        Task<WithdrawalPlaybook> GeneratePlaybookAsync(string planId, CancellationToken ct = default);
        Task<WithdrawalPlaybook> GeneratePlaybookAsync(Guid planId, CancellationToken ct = default);
        Task<WithdrawalChoreographySummary> GetChoreographySummaryAsync(CancellationToken ct = default);
    }

    public class WithdrawalChoreographyEngineService : IWithdrawalChoreographyEngineService
    {
        private readonly ILogger<WithdrawalChoreographyEngineService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IKoreIdService _koreIdService;
        private readonly FabricDbContext _dbContext;

        public enum WithdrawalStrategy { SIMULTANEOUS, STAGGERED, LOW_NOISE, DECOY_THEN_MAIN }

        private static readonly Dictionary<string, BankWithdrawalConfig> BankConfigs = new()
        {
            ["FNB"] = new BankWithdrawalConfig { BankCode = "FNB", BankName = "First National Bank", BIC = "FIRNZAJJXXX", Jurisdiction = "ZA", MaxSingleWithdrawal = 10000000m, DailyLimit = 50000000m, SupportedChannels = new[] { "RTGS", "EFT", "SWIFT" } },
            ["CAPITEC"] = new BankWithdrawalConfig { BankCode = "CAPITEC", BankName = "Capitec Bank", BIC = "CABORJJXXX", Jurisdiction = "ZA", MaxSingleWithdrawal = 5000000m, DailyLimit = 20000000m, SupportedChannels = new[] { "EFT", "SWIFT" } },
            ["ABSA"] = new BankWithdrawalConfig { BankCode = "ABSA", BankName = "ABSA Bank", BIC = "ABSAZAJJXXX", Jurisdiction = "ZA", MaxSingleWithdrawal = 15000000m, DailyLimit = 75000000m, SupportedChannels = new[] { "RTGS", "EFT", "SWIFT" } },
            ["NEDBANK"] = new BankWithdrawalConfig { BankCode = "NEDBANK", BankName = "Nedbank", BIC = "NEDSZAJJXXX", Jurisdiction = "ZA", MaxSingleWithdrawal = 12000000m, DailyLimit = 60000000m, SupportedChannels = new[] { "RTGS", "EFT", "SWIFT" } },
            ["HSBC"] = new BankWithdrawalConfig { BankCode = "HSBC", BankName = "HSBC", BIC = "HSBCDEFFXXX", Jurisdiction = "DE", MaxSingleWithdrawal = 50000000m, DailyLimit = 200000000m, SupportedChannels = new[] { "TARGET2", "SWIFT", "SEPA" } },
            ["BARCLAYS"] = new BankWithdrawalConfig { BankCode = "BARCLAYS", BankName = "Barclays", BIC = "BARCGB2LXXX", Jurisdiction = "UK", MaxSingleWithdrawal = 25000000m, DailyLimit = 100000000m, SupportedChannels = new[] { "CHAPS", "SWIFT", "BACS" } },
            ["JPM"] = new BankWithdrawalConfig { BankCode = "JPM", BankName = "JPMorgan Chase", BIC = "CHASUS33XXX", Jurisdiction = "US", MaxSingleWithdrawal = 100000000m, DailyLimit = 500000000m, SupportedChannels = new[] { "FEDWIRE", "SWIFT", "ACH" } },
            ["CITI"] = new BankWithdrawalConfig { BankCode = "CITI", BankName = "Citibank", BIC = "CITIUS33XXX", Jurisdiction = "US", MaxSingleWithdrawal = 75000000m, DailyLimit = 300000000m, SupportedChannels = new[] { "FEDWIRE", "SWIFT", "ACH" } }
        };

        public WithdrawalChoreographyEngineService(ILogger<WithdrawalChoreographyEngineService> logger, IAuditTrail auditTrail, IKoreIdService koreIdService, FabricDbContext dbContext)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _koreIdService = koreIdService;
            _dbContext = dbContext;
        }

        public async Task<WithdrawalPlanResult> CreateWithdrawalPlanAsync(WithdrawalPlanRequest request, CancellationToken ct = default)
        {
            var operationId = $"WCE-{DateTime.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}"[..32];
            _logger.LogInformation("WCE_V7.7.7: Creating withdrawal plan - Strategy={Strategy}, TotalAmount={Amount}", request.Strategy, request.TotalAmount);

            try
            {
                var planId = new Guid(RandomNumberGenerator.GetBytes(16)).ToString();
                var koreId = _koreIdService.GenerateSettlementKoreId();
                var strategy = Enum.Parse<WithdrawalStrategy>(request.Strategy.ToUpperInvariant().Replace("-", "_"));
                var steps = GenerateWithdrawalSteps(request, strategy, planId);

                var planEntity = new SettlementAuthorityWithdrawalPlanEntity
                {
                    PlanId = planId,
                    KoreId = koreId,
                    PlanName = request.PlanName ?? $"Withdrawal-{DateTime.UtcNow:yyyyMMdd-HHmmss}",
                    Strategy = strategy.ToString(),
                    PlanStatus = "PENDING",
                    TotalAmount = request.TotalAmount,
                    Currency = request.Currency ?? "ZAR",
                    TotalBanks = request.BankAllocations?.Count ?? 0,
                    BankTargetsJson = JsonSerializer.Serialize(request.BankAllocations),
                    PlannedAt = DateTime.UtcNow,
                    CreatedAt = DateTime.UtcNow,
                    CreatedBy = "WCE_V7.7.7"
                };

                planEntity.PlanHash = ComputePlanHash(planEntity);
                planEntity.LickSignature = await GenerateLickSignatureAsync(planEntity, ct);

                _dbContext.SettlementAuthorityWithdrawalPlans.Add(planEntity);
                foreach (var step in steps)
                {
                    _dbContext.SettlementAuthorityWithdrawalPlanSteps.Add(step);
                }
                await _dbContext.SaveChangesAsync(ct);

                await _auditTrail.LogAsync("WCE_PlanCreated", new { operationId, planId, strategy = strategy.ToString(), totalAmount = request.TotalAmount, bankCount = request.BankAllocations?.Count ?? 0, stepCount = steps.Count, timestamp = DateTime.UtcNow });

                return new WithdrawalPlanResult
                {
                    OperationId = operationId,
                    PlanId = planId,
                    Success = true,
                    PlanStatus = "PENDING",
                    Strategy = strategy.ToString(),
                    TotalAmount = request.TotalAmount,
                    Currency = request.Currency ?? "ZAR",
                    StepCount = steps.Count,
                    Steps = steps.Select(s => new WithdrawalStepSummary { StepId = s.StepId, StepOrder = s.StepOrder, BankCode = s.BankCode, Amount = s.Amount, StepStatus = s.StepStatus, ScheduledAt = s.ScheduledAt }).ToList(),
                    PlanHash = planEntity.PlanHash,
                    LickSignature = planEntity.LickSignature
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "WCE_V7.7.7: Failed to create withdrawal plan");
                await _auditTrail.LogAsync("WCE_PlanFailed", new { operationId, error = ex.Message, timestamp = DateTime.UtcNow });
                return new WithdrawalPlanResult { OperationId = operationId, Success = false, Error = ex.Message };
            }
        }

        public async Task<WithdrawalExecutionResult> ExecuteWithdrawalPlanAsync(string planId, CancellationToken ct = default)
        {
            var operationId = $"WCE-EXE-{DateTime.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}"[..32];
            try
            {
                var plan = await _dbContext.SettlementAuthorityWithdrawalPlans.FirstOrDefaultAsync(p => p.PlanId == planId, ct);
                if (plan == null) return new WithdrawalExecutionResult { OperationId = operationId, PlanId = planId, Success = false, Error = $"Plan not found: {planId}" };

                var steps = await _dbContext.SettlementAuthorityWithdrawalPlanSteps.Where(s => s.PlanId == planId).OrderBy(s => s.StepOrder).ToListAsync(ct);
                if (plan.PlanStatus != "PENDING" && plan.PlanStatus != "PAUSED") return new WithdrawalExecutionResult { OperationId = operationId, PlanId = planId, Success = false, Error = $"Plan cannot be executed in status: {plan.PlanStatus}" };

                plan.PlanStatus = "EXECUTING";
                plan.ExecutionStartedAt = DateTime.UtcNow;
                plan.UpdatedAt = DateTime.UtcNow;

                var executedSteps = new List<WithdrawalStepResult>();
                var strategy = Enum.Parse<WithdrawalStrategy>(plan.Strategy);

                foreach (var step in steps.Where(s => s.StepStatus == "PENDING"))
                {
                    var stepResult = await ExecuteWithdrawalStepAsync(step.StepId, ct);
                    executedSteps.Add(stepResult);
                    if (!stepResult.Success && strategy != WithdrawalStrategy.LOW_NOISE) { plan.PlanStatus = "PARTIALLY_EXECUTED"; break; }
                    if (strategy == WithdrawalStrategy.STAGGERED) await Task.Delay(TimeSpan.FromMinutes(5), ct);
                }

                var completedCount = steps.Count(s => s.StepStatus == "COMPLETED");
                var failedCount = steps.Count(s => s.StepStatus == "FAILED");
                var blockedCount = steps.Count(s => s.IsBlocked);

                plan.CompletedBanks = completedCount;
                plan.FailedBanks = failedCount;
                plan.BlockedBanks = blockedCount;

                if (completedCount == steps.Count) { plan.PlanStatus = "COMPLETED"; plan.ExecutionCompletedAt = DateTime.UtcNow; }
                else if (failedCount > 0 || blockedCount > 0) plan.PlanStatus = "PARTIALLY_EXECUTED";

                await _dbContext.SaveChangesAsync(ct);
                return new WithdrawalExecutionResult { OperationId = operationId, PlanId = planId, Success = plan.PlanStatus == "COMPLETED", PlanStatus = plan.PlanStatus, CompletedSteps = completedCount, FailedSteps = failedCount, BlockedSteps = blockedCount, TotalAmount = plan.TotalAmount, ExecutedSteps = executedSteps };
            }
            catch (Exception ex) { return new WithdrawalExecutionResult { OperationId = operationId, PlanId = planId, Success = false, Error = ex.Message }; }
        }

        public async Task<WithdrawalStepResult> ExecuteWithdrawalStepAsync(string stepId, CancellationToken ct = default)
        {
            var operationId = $"WCE-STEP-{DateTime.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}"[..32];
            try
            {
                var step = await _dbContext.SettlementAuthorityWithdrawalPlanSteps.FirstOrDefaultAsync(s => s.StepId == stepId, ct);
                if (step == null) return new WithdrawalStepResult { OperationId = operationId, StepId = stepId, Success = false, Error = $"Step not found: {stepId}" };
                if (step.IsBlocked) return new WithdrawalStepResult { OperationId = operationId, StepId = stepId, Success = false, Error = $"Step is blocked: {step.BlockReason}" };

                step.StepStatus = "EXECUTING";
                step.ExecutedAt = DateTime.UtcNow;
                step.UpdatedAt = DateTime.UtcNow;

                step.StepStatus = "COMPLETED";
                step.CompletedAt = DateTime.UtcNow;
                step.StepHash = ComputeStepHash(step);

                await _dbContext.SaveChangesAsync(ct);
                await _auditTrail.LogAsync("WCE_StepExecuted", new { operationId, stepId, planId = step.PlanId, bankCode = step.BankCode, amount = step.Amount, timestamp = DateTime.UtcNow });

                return new WithdrawalStepResult { OperationId = operationId, StepId = stepId, PlanId = step.PlanId, Success = true, StepStatus = "COMPLETED", BankCode = step.BankCode, Amount = step.Amount, AssertionId = step.AssertionId, EvidencePackId = step.EvidencePackId, ExecutedAt = step.ExecutedAt ?? DateTime.UtcNow };
            }
            catch (Exception ex) { return new WithdrawalStepResult { OperationId = operationId, StepId = stepId, Success = false, Error = ex.Message }; }
        }

        public async Task<WithdrawalPlanResult> AdaptToBlockAsync(string planId, string blockReason, CancellationToken ct = default)
        {
            var operationId = $"WCE-ADAPT-{DateTime.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}"[..32];
            try
            {
                var plan = await _dbContext.SettlementAuthorityWithdrawalPlans.FirstOrDefaultAsync(p => p.PlanId == planId, ct);
                if (plan == null) return new WithdrawalPlanResult { OperationId = operationId, Success = false, Error = $"Plan not found: {planId}" };

                var steps = await _dbContext.SettlementAuthorityWithdrawalPlanSteps.Where(s => s.PlanId == planId).ToListAsync(ct);
                var blockedSteps = steps.Where(s => s.IsBlocked).ToList();

                foreach (var blockedStep in blockedSteps)
                {
                    var alternativeBank = FindAlternativeBank(blockedStep.BankCode);
                    if (alternativeBank != null)
                    {
                        var newStep = new SettlementAuthorityWithdrawalPlanStepEntity
                        {
                            StepId = new Guid(RandomNumberGenerator.GetBytes(16)).ToString(),
                            PlanId = planId,
                            StepOrder = steps.Max(s => s.StepOrder) + 1,
                            BankName = alternativeBank.BankName,
                            BankSwift = alternativeBank.BIC,
                            BankCode = alternativeBank.BankCode,
                            Amount = blockedStep.Amount,
                            Currency = blockedStep.Currency,
                            StepStatus = "PENDING",
                            IsAdapted = true,
                            AdaptationReason = $"Adapted from blocked step {blockedStep.StepId}: {blockReason}",
                            CreatedAt = DateTime.UtcNow
                        };
                        _dbContext.SettlementAuthorityWithdrawalPlanSteps.Add(newStep);
                        steps.Add(newStep);
                    }
                }

                plan.AdaptationsJson = JsonSerializer.Serialize(new { adaptedAt = DateTime.UtcNow, reason = blockReason, blockedStepCount = blockedSteps.Count });
                plan.UpdatedAt = DateTime.UtcNow;
                await _dbContext.SaveChangesAsync(ct);

                return new WithdrawalPlanResult { OperationId = operationId, PlanId = planId, Success = true, PlanStatus = plan.PlanStatus, Strategy = plan.Strategy, TotalAmount = plan.TotalAmount, Currency = plan.Currency, StepCount = steps.Count, Steps = steps.Select(s => new WithdrawalStepSummary { StepId = s.StepId, StepOrder = s.StepOrder, BankCode = s.BankCode, Amount = s.Amount, StepStatus = s.StepStatus, ScheduledAt = s.ScheduledAt }).ToList() };
            }
            catch (Exception ex) { return new WithdrawalPlanResult { OperationId = operationId, Success = false, Error = ex.Message }; }
        }

        public async Task<List<SettlementAuthorityWithdrawalPlanEntity>> GetWithdrawalPlansAsync(string? status = null, CancellationToken ct = default)
        {
            var query = _dbContext.SettlementAuthorityWithdrawalPlans.AsQueryable();
            if (!string.IsNullOrEmpty(status)) query = query.Where(p => p.PlanStatus == status);
            return await query.OrderByDescending(p => p.CreatedAt).ToListAsync(ct);
        }

        public async Task<WithdrawalPlaybook> GeneratePlaybookAsync(string planId, CancellationToken ct = default)
        {
            try
            {
                var plan = await _dbContext.SettlementAuthorityWithdrawalPlans.FirstOrDefaultAsync(p => p.PlanId == planId, ct);
                if (plan == null) return new WithdrawalPlaybook { Error = $"Plan not found: {planId}" };

                var steps = await _dbContext.SettlementAuthorityWithdrawalPlanSteps.Where(s => s.PlanId == planId).OrderBy(s => s.StepOrder).ToListAsync(ct);
                var playbookSteps = steps.Select(s => new PlaybookStep { StepOrder = s.StepOrder, StepId = s.StepId, BankCode = s.BankCode, BankName = s.BankName, Amount = s.Amount, Currency = s.Currency, StepStatus = s.StepStatus, Channel = GetBankConfig(s.BankCode).SupportedChannels.FirstOrDefault(), ScheduledAt = s.ScheduledAt }).ToList();

                var playbook = new WithdrawalPlaybook { PlaybookId = new Guid(RandomNumberGenerator.GetBytes(16)).ToString(), PlanId = planId, PlanName = plan.PlanName, Strategy = plan.Strategy, GeneratedAt = DateTime.UtcNow, TotalAmount = plan.TotalAmount, Currency = plan.Currency, BankCount = plan.TotalBanks, Steps = playbookSteps, AuditHash = ComputePlanHash(plan) };
                plan.PlaybookPath = $"/playbooks/{playbook.PlaybookId}.json";
                await _dbContext.SaveChangesAsync(ct);
                return playbook;
            }
            catch (Exception ex) { return new WithdrawalPlaybook { Error = ex.Message }; }
        }

        public async Task<WithdrawalChoreographySummary> GetChoreographySummaryAsync(CancellationToken ct = default)
        {
            try
            {
                var plans = await _dbContext.SettlementAuthorityWithdrawalPlans.ToListAsync(ct);
                var steps = await _dbContext.SettlementAuthorityWithdrawalPlanSteps.ToListAsync(ct);

                return new WithdrawalChoreographySummary
                {
                    GeneratedAt = DateTime.UtcNow,
                    TotalPlans = plans.Count,
                    ActivePlans = plans.Count(p => p.PlanStatus == "EXECUTING"),
                    CompletedPlans = plans.Count(p => p.PlanStatus == "COMPLETED"),
                    FailedPlans = plans.Count(p => p.PlanStatus == "FAILED"),
                    BlockedPlans = plans.Count(p => p.BlockedBanks > 0),
                    TotalAmountPlanned = plans.Sum(p => p.TotalAmount),
                    TotalAmountWithdrawn = plans.Where(p => p.PlanStatus == "COMPLETED").Sum(p => p.TotalAmount),
                    OverallSuccessRate = plans.Count > 0 ? (decimal)plans.Count(p => p.PlanStatus == "COMPLETED") / plans.Count * 100 : 0,
                    RecentPlans = plans.OrderByDescending(p => p.CreatedAt).Take(10).Select(p => new RecentPlanSummary { PlanId = p.PlanId, PlanName = p.PlanName, Strategy = p.Strategy, Status = p.PlanStatus, TotalAmount = p.TotalAmount, CreatedAt = p.CreatedAt }).ToList()
                };
            }
            catch (Exception ex) { return new WithdrawalChoreographySummary { Error = ex.Message }; }
        }

        public async Task<WithdrawalExecutionResult> ExecuteWithdrawalPlanAsync(Guid planId, CancellationToken ct = default)
        {
            return await ExecuteWithdrawalPlanAsync(planId.ToString(), ct);
        }

        public async Task<WithdrawalStepResult> ExecuteWithdrawalStepAsync(Guid stepId, CancellationToken ct = default)
        {
            return await ExecuteWithdrawalStepAsync(stepId.ToString(), ct);
        }

        public async Task<WithdrawalPlanResult> AdaptToBlockAsync(Guid planId, string blockReason, CancellationToken ct = default)
        {
            return await AdaptToBlockAsync(planId.ToString(), blockReason, ct);
        }

        public async Task<WithdrawalPlaybook> GeneratePlaybookAsync(Guid planId, CancellationToken ct = default)
        {
            return await GeneratePlaybookAsync(planId.ToString(), ct);
        }

        private List<SettlementAuthorityWithdrawalPlanStepEntity> GenerateWithdrawalSteps(WithdrawalPlanRequest request, WithdrawalStrategy strategy, string planId)
        {
            var steps = new List<SettlementAuthorityWithdrawalPlanStepEntity>();
            var stepOrder = 1;
            var baseTime = request.ScheduledStartTime ?? DateTime.UtcNow.AddHours(1);

            foreach (var allocation in request.BankAllocations ?? new List<BankAllocation>())
            {
                var bankConfig = GetBankConfig(allocation.BankCode);
                var scheduledTime = strategy switch
                {
                    WithdrawalStrategy.SIMULTANEOUS => baseTime,
                    WithdrawalStrategy.STAGGERED => baseTime.AddMinutes(stepOrder * 30),
                    WithdrawalStrategy.LOW_NOISE => baseTime.AddHours(stepOrder * 2),
                    WithdrawalStrategy.DECOY_THEN_MAIN => stepOrder == 1 ? baseTime : baseTime.AddHours(4),
                    _ => baseTime
                };

                steps.Add(new SettlementAuthorityWithdrawalPlanStepEntity
                {
                    StepId = new Guid(RandomNumberGenerator.GetBytes(16)).ToString(),
                    PlanId = planId,
                    StepOrder = stepOrder,
                    BankName = bankConfig.BankName,
                    BankSwift = bankConfig.BIC,
                    BankCode = allocation.BankCode,
                    Amount = allocation.Amount,
                    Currency = allocation.Currency ?? "ZAR",
                    StepStatus = "PENDING",
                    ScheduledAt = scheduledTime,
                    CreatedAt = DateTime.UtcNow
                });
                stepOrder++;
            }
            return steps;
        }

        private BankWithdrawalConfig GetBankConfig(string bankCode) => BankConfigs.TryGetValue(bankCode.ToUpperInvariant(), out var config) ? config : new BankWithdrawalConfig { BankCode = bankCode, BankName = bankCode, BIC = "UNKNOWNXXX", Jurisdiction = "ZA", MaxSingleWithdrawal = 1000000m, DailyLimit = 5000000m, SupportedChannels = new[] { "SWIFT" } };
        private BankWithdrawalConfig? FindAlternativeBank(string blockedBankCode) { var jurisdiction = GetBankConfig(blockedBankCode).Jurisdiction; return BankConfigs.Values.FirstOrDefault(b => b.Jurisdiction == jurisdiction && b.BankCode != blockedBankCode); }
        private string ComputePlanHash(SettlementAuthorityWithdrawalPlanEntity plan) { var content = $"{plan.PlanId}|{plan.Strategy}|{plan.TotalAmount}|{plan.Currency}|{plan.CreatedAt:O}"; using var sha256 = SHA256.Create(); return Convert.ToHexString(sha256.ComputeHash(Encoding.UTF8.GetBytes(content))); }
        private string ComputeStepHash(SettlementAuthorityWithdrawalPlanStepEntity step) { var content = $"{step.StepId}|{step.PlanId}|{step.BankCode}|{step.Amount}|{step.StepStatus}|{step.UpdatedAt:O}"; using var sha256 = SHA256.Create(); return Convert.ToHexString(sha256.ComputeHash(Encoding.UTF8.GetBytes(content))); }
        private async Task<string> GenerateLickSignatureAsync(SettlementAuthorityWithdrawalPlanEntity plan, CancellationToken ct) { var content = $"WCE|{plan.PlanId}|{plan.Strategy}|{plan.TotalAmount}|{DateTime.UtcNow:O}"; using var sha256 = SHA256.Create(); return await Task.FromResult($"LICK-WCE-{Convert.ToHexString(sha256.ComputeHash(Encoding.UTF8.GetBytes(content)))[..32]}"); }
    }

    public class BankWithdrawalConfig { public string BankCode { get; set; } = string.Empty; public string BankName { get; set; } = string.Empty; public string BIC { get; set; } = string.Empty; public string Jurisdiction { get; set; } = string.Empty; public decimal MaxSingleWithdrawal { get; set; } public decimal DailyLimit { get; set; } public string[] SupportedChannels { get; set; } = Array.Empty<string>(); }
    public class WithdrawalPlanRequest { public string? PlanName { get; set; } public string Strategy { get; set; } = "SIMULTANEOUS"; public decimal TotalAmount { get; set; } public string? Currency { get; set; } public DateTime? ScheduledStartTime { get; set; } public List<BankAllocation>? BankAllocations { get; set; } }
    public class BankAllocation { public string BankCode { get; set; } = string.Empty; public decimal Amount { get; set; } public string? Currency { get; set; } }
    public class WithdrawalPlanResult { public string? OperationId { get; set; } public string? PlanId { get; set; } public bool Success { get; set; } public string? PlanStatus { get; set; } public string? Strategy { get; set; } public decimal TotalAmount { get; set; } public string? Currency { get; set; } public int StepCount { get; set; } public List<WithdrawalStepSummary> Steps { get; set; } = new(); public string? PlanHash { get; set; } public string? LickSignature { get; set; } public string? Error { get; set; } public string? Message { get; set; } }
    public class WithdrawalStepSummary { public string? StepId { get; set; } public int StepOrder { get; set; } public string? BankCode { get; set; } public decimal Amount { get; set; } public string? StepStatus { get; set; } public DateTime? ScheduledAt { get; set; } }
    public class WithdrawalExecutionResult { public string? OperationId { get; set; } public string? PlanId { get; set; } public bool Success { get; set; } public string? PlanStatus { get; set; } public int CompletedSteps { get; set; } public int FailedSteps { get; set; } public int BlockedSteps { get; set; } public decimal TotalAmount { get; set; } public List<WithdrawalStepResult> ExecutedSteps { get; set; } = new(); public string? Error { get; set; } }
    public class WithdrawalStepResult { public string? OperationId { get; set; } public string? StepId { get; set; } public string? PlanId { get; set; } public bool Success { get; set; } public string? StepStatus { get; set; } public string? BankCode { get; set; } public decimal Amount { get; set; } public string? AssertionId { get; set; } public string? EvidencePackId { get; set; } public DateTime ExecutedAt { get; set; } public string? Error { get; set; } public string? WithdrawalReference { get; set; } }
    public class WithdrawalPlaybook { public string? PlaybookId { get; set; } public string? PlanId { get; set; } public string? PlanName { get; set; } public string? Strategy { get; set; } public DateTime GeneratedAt { get; set; } public decimal TotalAmount { get; set; } public string? Currency { get; set; } public int BankCount { get; set; } public List<PlaybookStep> Steps { get; set; } = new(); public string? AuditHash { get; set; } public string? Error { get; set; } }
    public class PlaybookStep { public int StepOrder { get; set; } public string? StepId { get; set; } public string? BankCode { get; set; } public string? BankName { get; set; } public decimal Amount { get; set; } public string? Currency { get; set; } public string? StepStatus { get; set; } public string? Channel { get; set; } public DateTime? ScheduledAt { get; set; } }
    public class WithdrawalChoreographySummary { public DateTime GeneratedAt { get; set; } public int TotalPlans { get; set; } public int ActivePlans { get; set; } public int CompletedPlans { get; set; } public int FailedPlans { get; set; } public int BlockedPlans { get; set; } public decimal TotalAmountPlanned { get; set; } public decimal TotalAmountWithdrawn { get; set; } public decimal OverallSuccessRate { get; set; } public List<RecentPlanSummary> RecentPlans { get; set; } = new(); public string? Error { get; set; } }
    public class RecentPlanSummary { public string PlanId { get; set; } = string.Empty; public string? PlanName { get; set; } public string? Strategy { get; set; } public string? Status { get; set; } public decimal TotalAmount { get; set; } public DateTime CreatedAt { get; set; } }
}
