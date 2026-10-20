using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Fabric.Data.Data;
using Fabric.Data.Entities;
using KoreNet.TreasuryGrant.Models;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;

namespace KoreNet.TreasuryGrant.Engines;

/// <summary>
/// EF-backed IDevelopmentGrantEngine — grants, milestones and disbursements
/// persist in FabricDbContext. Business rules (amount bands, status
/// transitions, disbursement caps) are a faithful port of the in-memory
/// engine, including the durable engine configuration and grant sequence.
/// </summary>
public class EfDevelopmentGrantEngine : IDevelopmentGrantEngine
{
    private const string ConfigKey = "default";

    private readonly FabricDbContext _db;
    private readonly ILogger<EfDevelopmentGrantEngine> _logger;
    private GrantEngineConfiguration? _configCache;

    public EfDevelopmentGrantEngine(FabricDbContext db, ILogger<EfDevelopmentGrantEngine> logger)
    {
        _db = db;
        _logger = logger;
        _logger.LogInformation("EfDevelopmentGrantEngine initialized - durable grant store");
    }

    private async Task<TreasuryGrantConfigEntity> GetConfigRowAsync(CancellationToken ct)
    {
        var row = await _db.TreasuryGrantEngineConfig
            .FirstOrDefaultAsync(c => c.ConfigKey == ConfigKey, ct);

        if (row == null)
        {
            var defaults = new GrantEngineConfiguration();
            row = new TreasuryGrantConfigEntity
            {
                ConfigKey = ConfigKey,
                MaxGrantAmount = defaults.MaxGrantAmount,
                MinGrantAmount = defaults.MinGrantAmount,
                MaxMilestones = defaults.MaxMilestones,
                DefaultCostOfCapitalRate = defaults.DefaultCostOfCapitalRate,
                DefaultSupermajorityThreshold = defaults.DefaultSupermajorityThreshold,
                MaxDisbursementsPerGrant = defaults.MaxDisbursementsPerGrant,
                GrantSequence = 0,
                DefaultSegmentPercentagesJson = JsonSerializer.Serialize(
                    defaults.DefaultSegmentPercentages.ToDictionary(k => k.Key.ToString(), v => v.Value)),
                MetadataJson = JsonSerializer.Serialize(defaults.Metadata),
                UpdatedAtUtc = DateTime.UtcNow
            };
            _db.TreasuryGrantEngineConfig.Add(row);
            await _db.SaveChangesAsync(ct);
        }

        _configCache = ToModel(row);
        return row;
    }

    public async Task<Grant> CreateGrantAsync(
        GrantType grantType,
        string title,
        string description,
        string applicantId,
        string applicantName,
        decimal requestedAmount,
        string currency,
        AllocationSegment segment,
        DisbursementSchedule schedule,
        CancellationToken ct = default)
    {
        var configRow = await GetConfigRowAsync(ct);
        var configuration = _configCache!;

        if (requestedAmount < configuration.MinGrantAmount)
            throw new ArgumentOutOfRangeException(nameof(requestedAmount),
                $"Requested amount must be at least {configuration.MinGrantAmount} {currency}");

        if (requestedAmount > configuration.MaxGrantAmount)
            throw new ArgumentOutOfRangeException(nameof(requestedAmount),
                $"Requested amount cannot exceed {configuration.MaxGrantAmount} {currency}");

        var seq = ++configRow.GrantSequence;
        var grantId = $"GRT-{grantType.ToString()[..4].ToUpper()}-{seq:D6}-{DateTime.UtcNow:yyyyMMdd}";

        var entity = new TreasuryGrantEntity
        {
            GrantId = grantId,
            GrantType = grantType.ToString(),
            Title = title,
            Description = description,
            ApplicantId = applicantId,
            ApplicantName = applicantName,
            RequestedAmount = requestedAmount,
            Currency = currency,
            Status = GrantStatus.Draft.ToString(),
            Segment = segment.ToString(),
            DisbursementSchedule = schedule.ToString(),
            CostOfCapitalRate = configuration.DefaultCostOfCapitalRate,
            CostMethod = CostOfCapitalMethod.WeightedAverageCostOfCapital.ToString(),
            ApplicationDateUtc = DateTime.UtcNow,
            GenesisAnchorHash = ComputeAnchorHash(grantId, title)
        };

        _db.TreasuryGrants.Add(entity);
        await _db.SaveChangesAsync(ct);

        _logger.LogInformation(
            "Created grant {GrantId} for {Applicant}: {Amount} {Currency} ({Type}/{Segment})",
            grantId, applicantName, requestedAmount, currency, grantType, segment);

        return ToModel(entity, new(), new());
    }

    public async Task<Grant?> GetGrantAsync(string grantId, CancellationToken ct = default)
    {
        var entity = await _db.TreasuryGrants.AsNoTracking()
            .FirstOrDefaultAsync(g => g.GrantId == grantId, ct);
        if (entity == null) return null;

        var milestones = await _db.TreasuryGrantMilestones.AsNoTracking()
            .Where(m => m.GrantId == grantId).ToListAsync(ct);
        var disbursements = await _db.TreasuryGrantDisbursements.AsNoTracking()
            .Where(d => d.GrantId == grantId).ToListAsync(ct);

        return ToModel(entity, milestones, disbursements);
    }

    public async Task<List<Grant>> GetGrantsByStatusAsync(GrantStatus status, CancellationToken ct = default)
    {
        var statusName = status.ToString();
        var entities = await _db.TreasuryGrants.AsNoTracking()
            .Where(g => g.Status == statusName)
            .OrderByDescending(g => g.ApplicationDateUtc)
            .ToListAsync(ct);
        return await HydrateAsync(entities, ct);
    }

    public async Task<List<Grant>> GetGrantsBySegmentAsync(AllocationSegment segment, CancellationToken ct = default)
    {
        var segmentName = segment.ToString();
        var entities = await _db.TreasuryGrants.AsNoTracking()
            .Where(g => g.Segment == segmentName)
            .OrderByDescending(g => g.ApplicationDateUtc)
            .ToListAsync(ct);
        return await HydrateAsync(entities, ct);
    }

    public async Task<Grant> ApproveGrantAsync(
        string grantId, decimal approvedAmount, string approvedBy, CancellationToken ct = default)
    {
        var entity = await LoadGrantTrackedAsync(grantId, ct);
        var status = Enum.Parse<GrantStatus>(entity.Status);

        if (status != GrantStatus.Draft && status != GrantStatus.UnderReview)
            throw new InvalidOperationException(
                $"Grant {grantId} cannot be approved in status {entity.Status}");

        if (approvedAmount > entity.RequestedAmount)
            throw new InvalidOperationException(
                $"Approved amount ({approvedAmount}) cannot exceed requested amount ({entity.RequestedAmount})");

        entity.ApprovedAmount = approvedAmount;
        entity.Status = GrantStatus.Approved.ToString();
        entity.ApprovalDateUtc = DateTime.UtcNow;
        entity.ApprovedBy = approvedBy;

        await _db.SaveChangesAsync(ct);

        _logger.LogInformation(
            "Approved grant {GrantId}: {Amount} {Currency} by {ApprovedBy}",
            grantId, approvedAmount, entity.Currency, approvedBy);

        return await GetGrantAsync(grantId, ct)
            ?? throw new InvalidOperationException($"Grant {grantId} not found");
    }

    public async Task<Grant> UpdateGrantStatusAsync(
        string grantId, GrantStatus newStatus, CancellationToken ct = default)
    {
        var entity = await LoadGrantTrackedAsync(grantId, ct);
        var previousStatus = entity.Status;

        entity.Status = newStatus.ToString();
        if (newStatus == GrantStatus.Completed)
            entity.CompletionDateUtc = DateTime.UtcNow;

        await _db.SaveChangesAsync(ct);

        _logger.LogInformation(
            "Updated grant {GrantId} status: {Previous} -> {New}",
            grantId, previousStatus, newStatus);

        return await GetGrantAsync(grantId, ct)
            ?? throw new InvalidOperationException($"Grant {grantId} not found");
    }

    public async Task<GrantMilestone> AddMilestoneAsync(
        string grantId, string title, string description, decimal allocatedAmount,
        DateTime? targetDate, List<string> deliverables, CancellationToken ct = default)
    {
        await LoadGrantTrackedAsync(grantId, ct);
        var configuration = _configCache ?? ToModel(await GetConfigRowAsync(ct));

        var milestoneCount = await _db.TreasuryGrantMilestones
            .CountAsync(m => m.GrantId == grantId, ct);

        if (milestoneCount >= configuration.MaxMilestones)
            throw new InvalidOperationException(
                $"Grant {grantId} has reached the maximum number of milestones ({configuration.MaxMilestones})");

        var sequence = milestoneCount + 1;
        var milestoneId = $"{grantId}-MS-{sequence:D3}";

        var entity = new TreasuryGrantMilestoneEntity
        {
            MilestoneId = milestoneId,
            GrantId = grantId,
            Title = title,
            Description = description,
            SequenceNumber = sequence,
            AllocatedAmount = allocatedAmount,
            TargetDateUtc = targetDate,
            DeliverablesJson = JsonSerializer.Serialize(deliverables)
        };

        _db.TreasuryGrantMilestones.Add(entity);
        await _db.SaveChangesAsync(ct);

        _logger.LogInformation(
            "Added milestone {MilestoneId} to grant {GrantId}: {Title} ({Amount})",
            milestoneId, grantId, title, allocatedAmount);

        return ToModel(entity);
    }

    public async Task<GrantMilestone> CompleteMilestoneAsync(
        string grantId, string milestoneId, CancellationToken ct = default)
    {
        await LoadGrantTrackedAsync(grantId, ct);

        var entity = await _db.TreasuryGrantMilestones
            .FirstOrDefaultAsync(m => m.GrantId == grantId && m.MilestoneId == milestoneId, ct)
            ?? throw new InvalidOperationException($"Milestone {milestoneId} not found in grant {grantId}");

        entity.IsCompleted = true;
        entity.CompletionPercentage = 100;
        entity.CompletedDateUtc = DateTime.UtcNow;

        await _db.SaveChangesAsync(ct);

        _logger.LogInformation("Completed milestone {MilestoneId} in grant {GrantId}", milestoneId, grantId);

        return ToModel(entity);
    }

    public async Task<GrantDisbursement> RecordDisbursementAsync(
        string grantId, string milestoneId, decimal amount, string currency,
        string disbursedTo, string transactionReference, string approvedBy,
        CancellationToken ct = default)
    {
        var grant = await LoadGrantTrackedAsync(grantId, ct);
        var configuration = _configCache ?? ToModel(await GetConfigRowAsync(ct));
        var status = Enum.Parse<GrantStatus>(grant.Status);

        if (status != GrantStatus.Funded && status != GrantStatus.InProgress && status != GrantStatus.Approved)
            throw new InvalidOperationException(
                $"Grant {grantId} cannot receive disbursements in status {grant.Status}");

        var disbursementCount = await _db.TreasuryGrantDisbursements
            .CountAsync(d => d.GrantId == grantId, ct);

        if (disbursementCount >= configuration.MaxDisbursementsPerGrant)
            throw new InvalidOperationException(
                $"Grant {grantId} has reached the maximum number of disbursements");

        var disbursed = await _db.TreasuryGrantDisbursements
            .Where(d => d.GrantId == grantId)
            .SumAsync(d => (decimal?)d.Amount, ct) ?? 0m;

        var totalDisbursed = disbursed + amount;
        if (totalDisbursed > grant.ApprovedAmount)
            throw new InvalidOperationException(
                $"Disbursement of {amount} would exceed approved amount ({grant.ApprovedAmount}). Already disbursed: {disbursed}");

        var disbursementId = $"{grantId}-DSB-{disbursementCount + 1:D3}";

        var entity = new TreasuryGrantDisbursementEntity
        {
            DisbursementId = disbursementId,
            GrantId = grantId,
            MilestoneId = milestoneId,
            Amount = amount,
            Currency = currency,
            DisbursedAtUtc = DateTime.UtcNow,
            DisbursedTo = disbursedTo,
            TransactionReference = transactionReference,
            ApprovedBy = approvedBy
        };

        _db.TreasuryGrantDisbursements.Add(entity);

        if (status == GrantStatus.Approved)
            grant.Status = GrantStatus.InProgress.ToString();

        await _db.SaveChangesAsync(ct);

        _logger.LogInformation(
            "Recorded disbursement {DisbursementId} for grant {GrantId}: {Amount} {Currency} to {DisbursedTo}",
            disbursementId, grantId, amount, currency, disbursedTo);

        return ToModel(entity);
    }

    public GrantEngineConfiguration GetConfiguration()
    {
        return _configCache ?? new GrantEngineConfiguration();
    }

    public async Task UpdateConfigurationAsync(
        GrantEngineConfiguration configuration, CancellationToken ct = default)
    {
        var row = await GetConfigRowAsync(ct);

        row.MaxGrantAmount = configuration.MaxGrantAmount;
        row.MinGrantAmount = configuration.MinGrantAmount;
        row.MaxMilestones = configuration.MaxMilestones;
        row.DefaultCostOfCapitalRate = configuration.DefaultCostOfCapitalRate;
        row.DefaultSupermajorityThreshold = configuration.DefaultSupermajorityThreshold;
        row.MaxDisbursementsPerGrant = configuration.MaxDisbursementsPerGrant;
        row.DefaultSegmentPercentagesJson = JsonSerializer.Serialize(
            configuration.DefaultSegmentPercentages.ToDictionary(k => k.Key.ToString(), v => v.Value));
        row.MetadataJson = JsonSerializer.Serialize(configuration.Metadata);
        row.UpdatedAtUtc = DateTime.UtcNow;

        await _db.SaveChangesAsync(ct);
        _configCache = configuration;

        _logger.LogInformation(
            "Updated grant engine configuration: Max={Max}, Min={Min}, DefaultRate={Rate}%",
            configuration.MaxGrantAmount, configuration.MinGrantAmount,
            configuration.DefaultCostOfCapitalRate * 100);
    }

    private async Task<TreasuryGrantEntity> LoadGrantTrackedAsync(string grantId, CancellationToken ct)
    {
        return await _db.TreasuryGrants
            .FirstOrDefaultAsync(g => g.GrantId == grantId, ct)
            ?? throw new InvalidOperationException($"Grant {grantId} not found");
    }

    private async Task<List<Grant>> HydrateAsync(List<TreasuryGrantEntity> grants, CancellationToken ct)
    {
        var ids = grants.Select(g => g.GrantId).ToList();
        var milestones = await _db.TreasuryGrantMilestones.AsNoTracking()
            .Where(m => ids.Contains(m.GrantId)).ToListAsync(ct);
        var disbursements = await _db.TreasuryGrantDisbursements.AsNoTracking()
            .Where(d => ids.Contains(d.GrantId)).ToListAsync(ct);

        return grants.Select(g => ToModel(
            g,
            milestones.Where(m => m.GrantId == g.GrantId).ToList(),
            disbursements.Where(d => d.GrantId == g.GrantId).ToList())).ToList();
    }

    private static GrantEngineConfiguration ToModel(TreasuryGrantConfigEntity e)
    {
        var segmentPercentages =
            JsonSerializer.Deserialize<Dictionary<string, double>>(e.DefaultSegmentPercentagesJson) ?? new();
        return new GrantEngineConfiguration
        {
            MaxGrantAmount = e.MaxGrantAmount,
            MinGrantAmount = e.MinGrantAmount,
            MaxMilestones = e.MaxMilestones,
            DefaultCostOfCapitalRate = e.DefaultCostOfCapitalRate,
            DefaultSupermajorityThreshold = e.DefaultSupermajorityThreshold,
            MaxDisbursementsPerGrant = e.MaxDisbursementsPerGrant,
            DefaultSegmentPercentages = segmentPercentages
                .ToDictionary(k => Enum.Parse<AllocationSegment>(k.Key), v => v.Value),
            Metadata = JsonSerializer.Deserialize<Dictionary<string, string>>(e.MetadataJson) ?? new()
        };
    }

    private static Grant ToModel(
        TreasuryGrantEntity e,
        List<TreasuryGrantMilestoneEntity> milestones,
        List<TreasuryGrantDisbursementEntity> disbursements) => new()
    {
        GrantId = e.GrantId,
        GrantType = Enum.Parse<GrantType>(e.GrantType),
        Title = e.Title,
        Description = e.Description,
        ApplicantId = e.ApplicantId,
        ApplicantName = e.ApplicantName,
        RequestedAmount = e.RequestedAmount,
        ApprovedAmount = e.ApprovedAmount,
        Currency = e.Currency,
        Status = Enum.Parse<GrantStatus>(e.Status),
        Segment = Enum.Parse<AllocationSegment>(e.Segment),
        DisbursementSchedule = string.IsNullOrEmpty(e.DisbursementSchedule)
            ? default
            : Enum.Parse<DisbursementSchedule>(e.DisbursementSchedule),
        EvaluationCriteria = e.EvaluationCriteria,
        CostOfCapitalRate = e.CostOfCapitalRate,
        CostMethod = string.IsNullOrEmpty(e.CostMethod)
            ? CostOfCapitalMethod.WeightedAverageCostOfCapital
            : Enum.Parse<CostOfCapitalMethod>(e.CostMethod),
        ApplicationDate = e.ApplicationDateUtc,
        ApprovalDate = e.ApprovalDateUtc,
        CompletionDate = e.CompletionDateUtc,
        ApprovedBy = e.ApprovedBy,
        GenesisAnchorHash = e.GenesisAnchorHash,
        Milestones = milestones.OrderBy(m => m.SequenceNumber).Select(ToModel).ToList(),
        Disbursements = disbursements.OrderBy(d => d.DisbursedAtUtc).Select(ToModel).ToList(),
        Metadata = JsonSerializer.Deserialize<Dictionary<string, string>>(e.MetadataJson) ?? new()
    };

    private static GrantMilestone ToModel(TreasuryGrantMilestoneEntity e) => new()
    {
        MilestoneId = e.MilestoneId,
        Title = e.Title,
        Description = e.Description,
        SequenceNumber = e.SequenceNumber,
        AllocatedAmount = e.AllocatedAmount,
        CompletionPercentage = e.CompletionPercentage,
        IsCompleted = e.IsCompleted,
        TargetDate = e.TargetDateUtc,
        CompletedDate = e.CompletedDateUtc,
        Deliverables = JsonSerializer.Deserialize<List<string>>(e.DeliverablesJson) ?? new(),
        Metadata = JsonSerializer.Deserialize<Dictionary<string, string>>(e.MetadataJson) ?? new()
    };

    private static GrantDisbursement ToModel(TreasuryGrantDisbursementEntity e) => new()
    {
        DisbursementId = e.DisbursementId,
        GrantId = e.GrantId,
        MilestoneId = e.MilestoneId,
        Amount = e.Amount,
        Currency = e.Currency,
        DisbursedAt = e.DisbursedAtUtc,
        DisbursedTo = e.DisbursedTo,
        TransactionReference = e.TransactionReference,
        ApprovedBy = e.ApprovedBy,
        Metadata = JsonSerializer.Deserialize<Dictionary<string, string>>(e.MetadataJson) ?? new()
    };

    private static string ComputeAnchorHash(string identifier, string content)
    {
        var data = $"{identifier}|{content}|KORENET_GRANT_V7";
        var hash = SHA256.HashData(Encoding.UTF8.GetBytes(data));
        return Convert.ToHexString(hash);
    }
}

/// <summary>
/// EF-backed IAllocationSegmentationEngine — budgets and per-segment lines are
/// durable rows; the period→budget map is a FiscalPeriod index.
/// </summary>
public class EfAllocationSegmentationEngine : IAllocationSegmentationEngine
{
    private readonly FabricDbContext _db;
    private readonly ILogger<EfAllocationSegmentationEngine> _logger;

    private static readonly Dictionary<AllocationSegment, double> DefaultPercentages = new()
    {
        [AllocationSegment.CoreInfrastructure] = 0.25,
        [AllocationSegment.SovereignGovernance] = 0.15,
        [AllocationSegment.EconomicDevelopment] = 0.15,
        [AllocationSegment.SocialServices] = 0.10,
        [AllocationSegment.TechnologyInnovation] = 0.10,
        [AllocationSegment.OperationalReserve] = 0.08,
        [AllocationSegment.EmergencyFund] = 0.05,
        [AllocationSegment.DebtService] = 0.05,
        [AllocationSegment.PartnerDevelopment] = 0.05,
        [AllocationSegment.Contingency] = 0.02
    };

    public EfAllocationSegmentationEngine(
        FabricDbContext db, ILogger<EfAllocationSegmentationEngine> logger)
    {
        _db = db;
        _logger = logger;
        _logger.LogInformation("EfAllocationSegmentationEngine initialized - durable budgets");
    }

    public async Task<AllocationBudget> CreateBudgetAsync(
        string fiscalPeriod, decimal totalBudget, string currency,
        Dictionary<AllocationSegment, double>? customPercentages, CancellationToken ct = default)
    {
        if (totalBudget <= 0)
            throw new ArgumentOutOfRangeException(nameof(totalBudget), "Total budget must be positive");

        var percentages = customPercentages ?? DefaultPercentages;
        var totalPercentage = percentages.Values.Sum();

        if (Math.Abs(totalPercentage - 1.0) > 0.001)
            throw new ArgumentException(
                $"Allocation percentages must sum to 1.0 (currently {totalPercentage:F4})");

        var budgetId = $"BDG-{fiscalPeriod}-{DateTime.UtcNow:yyyyMMddHHmmss}";

        var budget = new TreasuryAllocationBudgetEntity
        {
            BudgetId = budgetId,
            FiscalPeriod = fiscalPeriod,
            TotalBudget = totalBudget,
            Currency = currency,
            RemainingBudget = totalBudget,
            GenesisAnchorHash = ComputeAnchorHash(budgetId, fiscalPeriod),
            CreatedAtUtc = DateTime.UtcNow
        };

        var lines = percentages.Select(kvp => new TreasuryAllocationLineEntity
        {
            BudgetId = budgetId,
            Segment = kvp.Key.ToString(),
            AllocationPercentage = kvp.Value,
            AllocatedAmount = Math.Round(totalBudget * (decimal)kvp.Value, 2),
            RemainingAmount = Math.Round(totalBudget * (decimal)kvp.Value, 2)
        }).ToList();

        budget.TotalAllocated = lines.Sum(l => l.AllocatedAmount);

        _db.TreasuryAllocationBudgets.Add(budget);
        _db.TreasuryAllocationLines.AddRange(lines);
        await _db.SaveChangesAsync(ct);

        _logger.LogInformation(
            "Created allocation budget {BudgetId} for {Period}: {Total} {Currency} across {Segments} segments",
            budgetId, fiscalPeriod, totalBudget, currency, lines.Count);

        return ToModel(budget, lines);
    }

    public async Task<AllocationBudget?> GetBudgetAsync(string budgetId, CancellationToken ct = default)
    {
        var budget = await _db.TreasuryAllocationBudgets.AsNoTracking()
            .FirstOrDefaultAsync(b => b.BudgetId == budgetId, ct);
        if (budget == null) return null;

        var lines = await _db.TreasuryAllocationLines.AsNoTracking()
            .Where(l => l.BudgetId == budgetId).ToListAsync(ct);

        return ToModel(budget, lines);
    }

    public async Task<AllocationBudget?> GetBudgetByPeriodAsync(
        string fiscalPeriod, CancellationToken ct = default)
    {
        var budget = await _db.TreasuryAllocationBudgets.AsNoTracking()
            .Where(b => b.FiscalPeriod == fiscalPeriod)
            .OrderByDescending(b => b.CreatedAtUtc)
            .FirstOrDefaultAsync(ct);

        return budget == null ? null : await GetBudgetAsync(budget.BudgetId, ct);
    }

    public async Task<AllocationLine?> GetSegmentAllocationAsync(
        string budgetId, AllocationSegment segment, CancellationToken ct = default)
    {
        var segmentName = segment.ToString();
        var line = await _db.TreasuryAllocationLines.AsNoTracking()
            .FirstOrDefaultAsync(l => l.BudgetId == budgetId && l.Segment == segmentName, ct);
        return line == null ? null : ToModel(line);
    }

    public async Task<AllocationBudget> RecordSegmentDisbursementAsync(
        string budgetId, AllocationSegment segment, decimal amount, CancellationToken ct = default)
    {
        var budget = await _db.TreasuryAllocationBudgets
            .FirstOrDefaultAsync(b => b.BudgetId == budgetId, ct)
            ?? throw new InvalidOperationException($"Budget {budgetId} not found");

        var segmentName = segment.ToString();
        var line = await _db.TreasuryAllocationLines
            .FirstOrDefaultAsync(l => l.BudgetId == budgetId && l.Segment == segmentName, ct)
            ?? throw new InvalidOperationException($"Segment {segment} not found in budget {budgetId}");

        if (amount > line.RemainingAmount)
            throw new InvalidOperationException(
                $"Disbursement of {amount} exceeds remaining allocation of {line.RemainingAmount} for segment {segment}");

        line.DisbursedAmount += amount;
        line.RemainingAmount -= amount;
        line.GrantCount++;

        budget.TotalDisbursed += amount;
        budget.RemainingBudget -= amount;

        await _db.SaveChangesAsync(ct);

        _logger.LogInformation(
            "Recorded disbursement of {Amount} in segment {Segment} of budget {BudgetId}. Remaining: {Remaining}",
            amount, segment, budgetId, line.RemainingAmount);

        return await GetBudgetAsync(budgetId, ct)
            ?? throw new InvalidOperationException($"Budget {budgetId} not found");
    }

    public async Task<List<AllocationBudget>> GetAllBudgetsAsync(CancellationToken ct = default)
    {
        var budgets = await _db.TreasuryAllocationBudgets.AsNoTracking()
            .OrderByDescending(b => b.CreatedAtUtc).ToListAsync(ct);

        var ids = budgets.Select(b => b.BudgetId).ToList();
        var lines = await _db.TreasuryAllocationLines.AsNoTracking()
            .Where(l => ids.Contains(l.BudgetId)).ToListAsync(ct);

        return budgets.Select(b =>
            ToModel(b, lines.Where(l => l.BudgetId == b.BudgetId).ToList())).ToList();
    }

    public async Task<Dictionary<AllocationSegment, decimal>> GetSegmentUtilizationAsync(
        string budgetId, CancellationToken ct = default)
    {
        if (!await _db.TreasuryAllocationBudgets.AnyAsync(b => b.BudgetId == budgetId, ct))
            throw new InvalidOperationException($"Budget {budgetId} not found");

        var lines = await _db.TreasuryAllocationLines.AsNoTracking()
            .Where(l => l.BudgetId == budgetId).ToListAsync(ct);

        return lines.ToDictionary(
            l => Enum.Parse<AllocationSegment>(l.Segment),
            l => l.AllocatedAmount > 0
                ? Math.Round(l.DisbursedAmount / l.AllocatedAmount * 100, 2)
                : 0m);
    }

    private static AllocationBudget ToModel(
        TreasuryAllocationBudgetEntity b, List<TreasuryAllocationLineEntity> lines) => new()
    {
        BudgetId = b.BudgetId,
        FiscalPeriod = b.FiscalPeriod,
        TotalBudget = b.TotalBudget,
        Currency = b.Currency,
        Allocations = lines.Select(ToModel).ToList(),
        TotalAllocated = b.TotalAllocated,
        TotalDisbursed = b.TotalDisbursed,
        RemainingBudget = b.RemainingBudget,
        CreatedAt = b.CreatedAtUtc,
        GenesisAnchorHash = b.GenesisAnchorHash,
        Metadata = JsonSerializer.Deserialize<Dictionary<string, string>>(b.MetadataJson) ?? new()
    };

    private static AllocationLine ToModel(TreasuryAllocationLineEntity l) => new()
    {
        Segment = Enum.Parse<AllocationSegment>(l.Segment),
        AllocatedAmount = l.AllocatedAmount,
        AllocationPercentage = l.AllocationPercentage,
        DisbursedAmount = l.DisbursedAmount,
        RemainingAmount = l.RemainingAmount,
        GrantCount = l.GrantCount,
        Metadata = JsonSerializer.Deserialize<Dictionary<string, string>>(l.MetadataJson) ?? new()
    };

    private static string ComputeAnchorHash(string identifier, string content)
    {
        var data = $"{identifier}|{content}|KORENET_ALLOCATION_V7";
        var hash = SHA256.HashData(Encoding.UTF8.GetBytes(data));
        return Convert.ToHexString(hash);
    }
}

/// <summary>
/// EF-backed ICostOfCapitalEngine — calculation history is an append-only
/// durable record. Formula validation and rate math are a faithful port of the
/// in-memory engine.
/// </summary>
public class EfCostOfCapitalEngine : ICostOfCapitalEngine
{
    private readonly FabricDbContext _db;
    private readonly ILogger<EfCostOfCapitalEngine> _logger;

    public EfCostOfCapitalEngine(FabricDbContext db, ILogger<EfCostOfCapitalEngine> logger)
    {
        _db = db;
        _logger = logger;
        _logger.LogInformation("EfCostOfCapitalEngine initialized - durable calculation history");
    }

    public async Task<CostOfCapitalResult> CalculateWACCAsync(
        double costOfDebt, double costOfEquity, double debtWeight,
        double equityWeight, double taxRate, CancellationToken ct = default)
    {
        ValidateWeights(debtWeight, equityWeight);
        ValidateRate(costOfDebt, nameof(costOfDebt));
        ValidateRate(costOfEquity, nameof(costOfEquity));
        ValidateRate(taxRate, nameof(taxRate));

        var wacc = (debtWeight * costOfDebt * (1 - taxRate)) + (equityWeight * costOfEquity);
        var calculationId = GenerateCalculationId("WACC");

        var result = new CostOfCapitalResult
        {
            CalculationId = calculationId,
            Method = CostOfCapitalMethod.WeightedAverageCostOfCapital,
            CostOfDebt = costOfDebt,
            CostOfEquity = costOfEquity,
            DebtWeight = debtWeight,
            EquityWeight = equityWeight,
            TaxRate = taxRate,
            CalculatedRate = Math.Round(wacc, 6),
            RateDescription = $"WACC = ({debtWeight:P1} x {costOfDebt:P2} x (1 - {taxRate:P2})) + ({equityWeight:P1} x {costOfEquity:P2}) = {wacc:P4}",
            CalculatedAt = DateTime.UtcNow,
            GenesisAnchorHash = ComputeAnchorHash(calculationId, wacc.ToString("F6")),
            InputParameters = new Dictionary<string, string>
            {
                ["CostOfDebt"] = costOfDebt.ToString("F6"),
                ["CostOfEquity"] = costOfEquity.ToString("F6"),
                ["DebtWeight"] = debtWeight.ToString("F6"),
                ["EquityWeight"] = equityWeight.ToString("F6"),
                ["TaxRate"] = taxRate.ToString("F6")
            }
        };

        await PersistAsync(result, ct);
        return result;
    }

    public async Task<CostOfCapitalResult> CalculateRiskFreeRatePlusSpreadAsync(
        double riskFreeRate, double creditSpread, CancellationToken ct = default)
    {
        ValidateRate(riskFreeRate, nameof(riskFreeRate));

        if (creditSpread < 0)
            throw new ArgumentOutOfRangeException(nameof(creditSpread), "Credit spread cannot be negative");

        var rate = riskFreeRate + creditSpread;
        var calculationId = GenerateCalculationId("RFRS");

        var result = new CostOfCapitalResult
        {
            CalculationId = calculationId,
            Method = CostOfCapitalMethod.RiskFreeRatePlusSpread,
            RiskFreeRate = riskFreeRate,
            CreditSpread = creditSpread,
            CalculatedRate = Math.Round(rate, 6),
            RateDescription = $"Risk-Free + Spread = {riskFreeRate:P4} + {creditSpread:P4} = {rate:P4}",
            CalculatedAt = DateTime.UtcNow,
            GenesisAnchorHash = ComputeAnchorHash(calculationId, rate.ToString("F6")),
            InputParameters = new Dictionary<string, string>
            {
                ["RiskFreeRate"] = riskFreeRate.ToString("F6"),
                ["CreditSpread"] = creditSpread.ToString("F6")
            }
        };

        await PersistAsync(result, ct);
        return result;
    }

    public async Task<CostOfCapitalResult> CalculateHurdleRateAsync(
        double riskFreeRate, double equityRiskPremium,
        double projectSpecificPremium, CancellationToken ct = default)
    {
        ValidateRate(riskFreeRate, nameof(riskFreeRate));

        if (equityRiskPremium < 0)
            throw new ArgumentOutOfRangeException(nameof(equityRiskPremium), "Equity risk premium cannot be negative");

        if (projectSpecificPremium < 0)
            throw new ArgumentOutOfRangeException(nameof(projectSpecificPremium), "Project-specific premium cannot be negative");

        var hurdleRate = riskFreeRate + equityRiskPremium + projectSpecificPremium;
        var calculationId = GenerateCalculationId("HRDL");

        var result = new CostOfCapitalResult
        {
            CalculationId = calculationId,
            Method = CostOfCapitalMethod.HurdleRate,
            RiskFreeRate = riskFreeRate,
            EquityRiskPremium = equityRiskPremium,
            CalculatedRate = Math.Round(hurdleRate, 6),
            RateDescription = $"Hurdle Rate = {riskFreeRate:P4} + {equityRiskPremium:P4} + {projectSpecificPremium:P4} = {hurdleRate:P4}",
            CalculatedAt = DateTime.UtcNow,
            GenesisAnchorHash = ComputeAnchorHash(calculationId, hurdleRate.ToString("F6")),
            InputParameters = new Dictionary<string, string>
            {
                ["RiskFreeRate"] = riskFreeRate.ToString("F6"),
                ["EquityRiskPremium"] = equityRiskPremium.ToString("F6"),
                ["ProjectSpecificPremium"] = projectSpecificPremium.ToString("F6")
            }
        };

        await PersistAsync(result, ct);
        return result;
    }

    public async Task<CostOfCapitalResult> CalculateSocialDiscountRateAsync(
        double pureTimePreference, double elasticityOfMarginalUtility,
        double growthRateOfConsumption, CancellationToken ct = default)
    {
        if (pureTimePreference < 0 || pureTimePreference > 0.1)
            throw new ArgumentOutOfRangeException(nameof(pureTimePreference),
                "Pure time preference should be between 0 and 0.1");

        if (elasticityOfMarginalUtility < 0 || elasticityOfMarginalUtility > 5)
            throw new ArgumentOutOfRangeException(nameof(elasticityOfMarginalUtility),
                "Elasticity of marginal utility should be between 0 and 5");

        var sdr = pureTimePreference + (elasticityOfMarginalUtility * growthRateOfConsumption);
        var calculationId = GenerateCalculationId("SDR");

        var result = new CostOfCapitalResult
        {
            CalculationId = calculationId,
            Method = CostOfCapitalMethod.SocialDiscountRate,
            SocialDiscountRate = Math.Round(sdr, 6),
            CalculatedRate = Math.Round(sdr, 6),
            RateDescription = $"Ramsey SDR = {pureTimePreference:F4} + ({elasticityOfMarginalUtility:F2} x {growthRateOfConsumption:F4}) = {sdr:P4}",
            CalculatedAt = DateTime.UtcNow,
            GenesisAnchorHash = ComputeAnchorHash(calculationId, sdr.ToString("F6")),
            InputParameters = new Dictionary<string, string>
            {
                ["PureTimePreference"] = pureTimePreference.ToString("F6"),
                ["ElasticityOfMarginalUtility"] = elasticityOfMarginalUtility.ToString("F6"),
                ["GrowthRateOfConsumption"] = growthRateOfConsumption.ToString("F6")
            }
        };

        await PersistAsync(result, ct);
        return result;
    }

    public async Task<CostOfCapitalResult?> GetCalculationAsync(
        string calculationId, CancellationToken ct = default)
    {
        var entity = await _db.TreasuryCostOfCapitalCalculations.AsNoTracking()
            .FirstOrDefaultAsync(c => c.CalculationId == calculationId, ct);
        return entity == null ? null : ToModel(entity);
    }

    public async Task<List<CostOfCapitalResult>> GetCalculationHistoryAsync(
        CancellationToken ct = default)
    {
        var entities = await _db.TreasuryCostOfCapitalCalculations.AsNoTracking()
            .OrderByDescending(c => c.CalculatedAtUtc).ToListAsync(ct);
        return entities.Select(ToModel).ToList();
    }

    private async Task PersistAsync(CostOfCapitalResult r, CancellationToken ct)
    {
        _db.TreasuryCostOfCapitalCalculations.Add(new TreasuryCostOfCapitalEntity
        {
            CalculationId = r.CalculationId,
            Method = r.Method.ToString(),
            RiskFreeRate = r.RiskFreeRate,
            CreditSpread = r.CreditSpread,
            EquityRiskPremium = r.EquityRiskPremium,
            DebtWeight = r.DebtWeight,
            EquityWeight = r.EquityWeight,
            CostOfDebt = r.CostOfDebt,
            CostOfEquity = r.CostOfEquity,
            TaxRate = r.TaxRate,
            SocialDiscountRate = r.SocialDiscountRate,
            CalculatedRate = r.CalculatedRate,
            RateDescription = r.RateDescription,
            CalculatedAtUtc = r.CalculatedAt,
            GenesisAnchorHash = r.GenesisAnchorHash,
            InputParametersJson = JsonSerializer.Serialize(r.InputParameters),
            MetadataJson = JsonSerializer.Serialize(r.Metadata)
        });
        await _db.SaveChangesAsync(ct);
    }

    private static CostOfCapitalResult ToModel(TreasuryCostOfCapitalEntity e) => new()
    {
        CalculationId = e.CalculationId,
        Method = Enum.Parse<CostOfCapitalMethod>(e.Method),
        RiskFreeRate = e.RiskFreeRate,
        CreditSpread = e.CreditSpread,
        EquityRiskPremium = e.EquityRiskPremium,
        DebtWeight = e.DebtWeight,
        EquityWeight = e.EquityWeight,
        CostOfDebt = e.CostOfDebt,
        CostOfEquity = e.CostOfEquity,
        TaxRate = e.TaxRate,
        SocialDiscountRate = e.SocialDiscountRate,
        CalculatedRate = e.CalculatedRate,
        RateDescription = e.RateDescription,
        CalculatedAt = e.CalculatedAtUtc,
        GenesisAnchorHash = e.GenesisAnchorHash,
        InputParameters =
            JsonSerializer.Deserialize<Dictionary<string, string>>(e.InputParametersJson) ?? new(),
        Metadata = JsonSerializer.Deserialize<Dictionary<string, string>>(e.MetadataJson) ?? new()
    };

    private static void ValidateWeights(double debtWeight, double equityWeight)
    {
        if (debtWeight < 0 || debtWeight > 1)
            throw new ArgumentOutOfRangeException(nameof(debtWeight), "Debt weight must be between 0 and 1");

        if (equityWeight < 0 || equityWeight > 1)
            throw new ArgumentOutOfRangeException(nameof(equityWeight), "Equity weight must be between 0 and 1");

        if (Math.Abs(debtWeight + equityWeight - 1.0) > 0.001)
            throw new ArgumentException(
                $"Debt weight ({debtWeight}) and equity weight ({equityWeight}) must sum to 1.0");
    }

    private static void ValidateRate(double rate, string paramName)
    {
        if (rate < 0 || rate > 1)
            throw new ArgumentOutOfRangeException(paramName, $"{paramName} must be between 0 and 1");
    }

    private static string GenerateCalculationId(string prefix)
    {
        return $"COC-{prefix}-{DateTime.UtcNow:yyyyMMddHHmmss}-{ComputeShortHash(Guid.NewGuid().ToString())}";
    }

    private static string ComputeAnchorHash(string identifier, string content)
    {
        var data = $"{identifier}|{content}|KORENET_COSTOFCAPITAL_V7";
        var hash = SHA256.HashData(Encoding.UTF8.GetBytes(data));
        return Convert.ToHexString(hash);
    }

    private static string ComputeShortHash(string input)
    {
        var hash = SHA256.HashData(Encoding.UTF8.GetBytes(input));
        return Convert.ToHexString(hash)[..8].ToUpper();
    }
}
