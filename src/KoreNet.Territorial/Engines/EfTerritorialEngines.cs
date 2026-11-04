using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Fabric.Data.Data;
using Fabric.Data.Entities;
using KoreNet.Territorial.Models;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;

namespace KoreNet.Territorial.Engines;

/// <summary>
/// EF-backed ITerritorialEngine — pathways and conflict-of-law rules persist in
/// FabricDbContext instead of process-local dictionaries. Default rules are
/// seeded idempotently on first use. Validation logic is a faithful port of the
/// in-memory engine (fail-closed on unilateral claims).
/// </summary>
public class EfTerritorialEngine : ITerritorialEngine
{
    private readonly FabricDbContext _db;
    private readonly ILogger<EfTerritorialEngine> _logger;
    private bool _defaultsSeeded;

    public EfTerritorialEngine(FabricDbContext db, ILogger<EfTerritorialEngine> logger)
    {
        _db = db;
        _logger = logger;
        _logger.LogInformation("EfTerritorialEngine initialized - durable territorial governance");
    }

    public async Task<AcquisitionPathway> RegisterPathwayAsync(
        AcquisitionPathwayType pathwayType,
        string name,
        string description,
        string targetJurisdiction,
        string legalFramework,
        List<string> prerequisites,
        CancellationToken ct = default)
    {
        await EnsureDefaultRulesSeededAsync(ct);

        var pathwayId =
            $"TERR-{pathwayType.ToString()[..4].ToUpper()}-{DateTime.UtcNow:yyyyMMddHHmmss}-{ComputeShortHash(name)}";

        var entity = new TerritorialPathwayEntity
        {
            PathwayId = pathwayId,
            PathwayType = pathwayType.ToString(),
            Name = name,
            Description = description,
            TargetJurisdiction = targetJurisdiction,
            LegalFramework = legalFramework,
            PrerequisitesJson = JsonSerializer.Serialize(prerequisites),
            RequiresHostConsent = true,
            IsUnilateral = false,
            CreatedAtUtc = DateTime.UtcNow,
            GenesisAnchorHash = ComputeAnchorHash(pathwayId, name)
        };

        _db.TerritorialPathways.Add(entity);
        await _db.SaveChangesAsync(ct);

        _logger.LogInformation(
            "Registered territorial pathway {PathwayId} ({PathwayType}) targeting {Jurisdiction}",
            pathwayId, pathwayType, targetJurisdiction);

        return ToModel(entity);
    }

    public async Task<AcquisitionPathway?> GetPathwayAsync(
        string pathwayId,
        CancellationToken ct = default)
    {
        var entity = await _db.TerritorialPathways
            .AsNoTracking()
            .FirstOrDefaultAsync(p => p.PathwayId == pathwayId, ct);
        return entity == null ? null : ToModel(entity);
    }

    public async Task<List<AcquisitionPathway>> GetAllPathwaysAsync(
        CancellationToken ct = default)
    {
        var entities = await _db.TerritorialPathways
            .AsNoTracking()
            .OrderBy(p => p.CreatedAtUtc)
            .ToListAsync(ct);
        return entities.Select(ToModel).ToList();
    }

    public Task<TerritorialValidationResult> ValidatePathwayAsync(
        AcquisitionPathway pathway,
        CancellationToken ct = default)
    {
        var result = new TerritorialValidationResult
        {
            IsValid = true,
            PathwayId = pathway.PathwayId,
            ValidatedAt = DateTime.UtcNow
        };

        if (pathway.IsUnilateral)
        {
            result.IsValid = false;
            result.ContainsUnilateralClaim = true;
            result.Violations.Add(
                "UNILATERAL_CLAIM: No unilateral territorial claim is permitted in the system. " +
                "All territorial acquisition must proceed through lawful, consensual pathways.");
        }

        if (!pathway.RequiresHostConsent)
        {
            result.Warnings.Add(
                "HOST_CONSENT: Pathway does not require host jurisdiction consent. " +
                "This may conflict with the Host Law Supremacy acknowledgment.");
        }

        if (string.IsNullOrEmpty(pathway.LegalFramework))
        {
            result.Warnings.Add(
                "LEGAL_FRAMEWORK: No legal framework specified. " +
                "All pathways should reference applicable legal frameworks.");
        }

        if (pathway.Prerequisites.Count == 0)
        {
            result.Warnings.Add(
                "PREREQUISITES: No prerequisites defined. " +
                "Territorial pathways should specify regulatory and legal prerequisites.");
        }

        return Task.FromResult(result);
    }

    public async Task<ConflictOfLawRule> RegisterConflictRuleAsync(
        string primaryJurisdiction,
        string secondaryJurisdiction,
        ConflictResolutionMethod method,
        string description,
        int priorityOrder,
        CancellationToken ct = default)
    {
        await EnsureDefaultRulesSeededAsync(ct);

        var ruleId = $"CLR-{primaryJurisdiction}-{secondaryJurisdiction}-{priorityOrder:D3}";

        var entity = await _db.TerritorialConflictRules
            .FirstOrDefaultAsync(r => r.RuleId == ruleId, ct);

        if (entity == null)
        {
            entity = new TerritorialConflictRuleEntity { RuleId = ruleId };
            _db.TerritorialConflictRules.Add(entity);
        }

        entity.PrimaryJurisdiction = primaryJurisdiction;
        entity.SecondaryJurisdiction = secondaryJurisdiction;
        entity.ResolutionMethod = method.ToString();
        entity.Description = description;
        entity.PriorityOrder = priorityOrder;
        entity.HostLawPrevails = method == ConflictResolutionMethod.HostLawPrevails;
        entity.EffectiveFromUtc = DateTime.UtcNow;
        entity.GenesisAnchorHash = ComputeAnchorHash(ruleId, description);

        await _db.SaveChangesAsync(ct);

        _logger.LogInformation(
            "Registered conflict-of-law rule {RuleId}: {Primary} vs {Secondary} -> {Method}",
            ruleId, primaryJurisdiction, secondaryJurisdiction, method);

        return ToModel(entity);
    }

    public async Task<List<ConflictOfLawRule>> GetConflictRulesAsync(
        string jurisdiction,
        CancellationToken ct = default)
    {
        await EnsureDefaultRulesSeededAsync(ct);

        var entities = await _db.TerritorialConflictRules
            .AsNoTracking()
            .Where(r => r.PrimaryJurisdiction == jurisdiction || r.SecondaryJurisdiction == jurisdiction)
            .OrderBy(r => r.PriorityOrder)
            .ToListAsync(ct);
        return entities.Select(ToModel).ToList();
    }

    public async Task<ConflictOfLawRule?> ResolveConflictAsync(
        string primaryJurisdiction,
        string secondaryJurisdiction,
        CancellationToken ct = default)
    {
        await EnsureDefaultRulesSeededAsync(ct);

        var rule = await _db.TerritorialConflictRules
            .AsNoTracking()
            .Where(r =>
                (r.PrimaryJurisdiction == primaryJurisdiction && r.SecondaryJurisdiction == secondaryJurisdiction) ||
                (r.PrimaryJurisdiction == secondaryJurisdiction && r.SecondaryJurisdiction == primaryJurisdiction))
            .OrderBy(r => r.PriorityOrder)
            .FirstOrDefaultAsync(ct);

        if (rule == null)
        {
            rule = await _db.TerritorialConflictRules
                .AsNoTracking()
                .Where(r => r.PrimaryJurisdiction == "DEFAULT" &&
                            r.ResolutionMethod == ConflictResolutionMethod.HostLawPrevails.ToString())
                .FirstOrDefaultAsync(ct);
        }

        return rule == null ? null : ToModel(rule);
    }

    private async Task EnsureDefaultRulesSeededAsync(CancellationToken ct)
    {
        if (_defaultsSeeded) return;
        _defaultsSeeded = true;

        var defaults = new[]
        {
            ("HOST", "KORE", ConflictResolutionMethod.HostLawPrevails, 1,
                "Host jurisdiction law prevails over Kore Nation internal rules in all cases of direct conflict"),
            ("INTERNATIONAL", "KORE", ConflictResolutionMethod.InternationalArbitration, 2,
                "International law disputes resolved through arbitration under UNCITRAL or ICC rules"),
            ("TREATY", "KORE", ConflictResolutionMethod.TreatyProvisionApplies, 3,
                "Where a bilateral treaty exists, treaty provisions govern the specific subject matter"),
            ("DEFAULT", "KORE", ConflictResolutionMethod.HostLawPrevails, 10,
                "Default rule: host jurisdiction law prevails in absence of specific treaty or agreement")
        };

        var seeded = false;
        foreach (var (primary, secondary, method, priority, description) in defaults)
        {
            var ruleId = $"CLR-{primary}-{secondary}-{priority:D3}";
            if (await _db.TerritorialConflictRules.AnyAsync(r => r.RuleId == ruleId, ct))
                continue;

            _db.TerritorialConflictRules.Add(new TerritorialConflictRuleEntity
            {
                RuleId = ruleId,
                PrimaryJurisdiction = primary,
                SecondaryJurisdiction = secondary,
                ResolutionMethod = method.ToString(),
                Description = description,
                PriorityOrder = priority,
                HostLawPrevails = method == ConflictResolutionMethod.HostLawPrevails,
                EffectiveFromUtc = DateTime.UtcNow,
                GenesisAnchorHash = ComputeAnchorHash(ruleId, description)
            });
            seeded = true;
        }

        if (seeded)
            await _db.SaveChangesAsync(ct);
    }

    private static AcquisitionPathway ToModel(TerritorialPathwayEntity e) => new()
    {
        PathwayId = e.PathwayId,
        PathwayType = Enum.Parse<AcquisitionPathwayType>(e.PathwayType),
        Name = e.Name,
        Description = e.Description,
        TargetJurisdiction = e.TargetJurisdiction,
        LegalFramework = e.LegalFramework,
        Prerequisites = JsonSerializer.Deserialize<List<string>>(e.PrerequisitesJson) ?? new(),
        RegulatoryRequirements =
            JsonSerializer.Deserialize<List<string>>(e.RegulatoryRequirementsJson) ?? new(),
        EstimatedTimeline = e.EstimatedTimeline,
        RiskAssessment = e.RiskAssessment,
        RequiresHostConsent = e.RequiresHostConsent,
        IsUnilateral = e.IsUnilateral,
        CreatedAt = e.CreatedAtUtc,
        GenesisAnchorHash = e.GenesisAnchorHash,
        Metadata = JsonSerializer.Deserialize<Dictionary<string, string>>(e.MetadataJson) ?? new()
    };

    private static ConflictOfLawRule ToModel(TerritorialConflictRuleEntity e) => new()
    {
        RuleId = e.RuleId,
        PrimaryJurisdiction = e.PrimaryJurisdiction,
        SecondaryJurisdiction = e.SecondaryJurisdiction,
        ResolutionMethod = Enum.Parse<ConflictResolutionMethod>(e.ResolutionMethod),
        Description = e.Description,
        PriorityOrder = e.PriorityOrder,
        HostLawPrevails = e.HostLawPrevails,
        ApplicableTreatyId = e.ApplicableTreatyId,
        EscalationPath = e.EscalationPath,
        EffectiveFrom = e.EffectiveFromUtc,
        GenesisAnchorHash = e.GenesisAnchorHash,
        Metadata = JsonSerializer.Deserialize<Dictionary<string, string>>(e.MetadataJson) ?? new()
    };

    private static string ComputeAnchorHash(params string[] parts)
    {
        var input = string.Join("|", parts);
        var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(input));
        return $"SHA256:{Convert.ToHexString(bytes)}";
    }

    private static string ComputeShortHash(string input)
    {
        var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(input));
        return Convert.ToHexString(bytes)[..8];
    }
}

/// <summary>
/// EF-backed ITreatyTemplateEngine — delegates template generation to the
/// in-memory generator (pure computation, no authoritative state), then
/// persists generated templates so they survive restarts and are visible
/// across replicas.
/// </summary>
public class EfTreatyTemplateEngine : ITreatyTemplateEngine
{
    private readonly FabricDbContext _db;
    private readonly TreatyTemplateEngine _generator;
    private readonly ILogger<EfTreatyTemplateEngine> _logger;

    public EfTreatyTemplateEngine(
        FabricDbContext db,
        ILogger<EfTreatyTemplateEngine> logger,
        ILogger<TreatyTemplateEngine> generatorLogger)
    {
        _db = db;
        _logger = logger;
        _generator = new TreatyTemplateEngine(generatorLogger);
        _logger.LogInformation("EfTreatyTemplateEngine initialized - durable treaty templates");
    }

    public async Task<TreatyTemplate> GenerateTemplateAsync(
        TreatyType treatyType,
        string counterpartyPlaceholder,
        CancellationToken ct = default)
    {
        var template = await _generator.GenerateTemplateAsync(treatyType, counterpartyPlaceholder, ct);

        var entity = new TerritorialTreatyTemplateEntity
        {
            TemplateId = template.TemplateId,
            TreatyType = template.TreatyType.ToString(),
            Title = template.Title,
            Preamble = template.Preamble,
            ArticlesJson = JsonSerializer.Serialize(template.Articles),
            CounterpartyPlaceholder = template.CounterpartyPlaceholder,
            GoverningLaw = template.GoverningLaw,
            DisputeResolution = template.DisputeResolution,
            TerminationClause = template.TerminationClause,
            DurationYears = template.DurationYears,
            CreatedAtUtc = template.CreatedAt,
            Version = template.Version,
            GenesisAnchorHash = template.GenesisAnchorHash,
            MetadataJson = JsonSerializer.Serialize(template.Metadata)
        };

        _db.TerritorialTreatyTemplates.Add(entity);
        await _db.SaveChangesAsync(ct);

        _logger.LogInformation(
            "Persisted treaty template {TemplateId} ({TreatyType})",
            template.TemplateId, treatyType);

        return template;
    }

    public async Task<TreatyTemplate?> GetTemplateAsync(
        string templateId,
        CancellationToken ct = default)
    {
        var entity = await _db.TerritorialTreatyTemplates
            .AsNoTracking()
            .FirstOrDefaultAsync(t => t.TemplateId == templateId, ct);
        return entity == null ? null : ToModel(entity);
    }

    public async Task<List<TreatyTemplate>> GetTemplatesByTypeAsync(
        TreatyType treatyType,
        CancellationToken ct = default)
    {
        var typeName = treatyType.ToString();
        var entities = await _db.TerritorialTreatyTemplates
            .AsNoTracking()
            .Where(t => t.TreatyType == typeName)
            .OrderBy(t => t.CreatedAtUtc)
            .ToListAsync(ct);
        return entities.Select(ToModel).ToList();
    }

    public async Task<List<TreatyTemplate>> GetAllTemplatesAsync(
        CancellationToken ct = default)
    {
        var entities = await _db.TerritorialTreatyTemplates
            .AsNoTracking()
            .OrderBy(t => t.CreatedAtUtc)
            .ToListAsync(ct);
        return entities.Select(ToModel).ToList();
    }

    private static TreatyTemplate ToModel(TerritorialTreatyTemplateEntity e) => new()
    {
        TemplateId = e.TemplateId,
        TreatyType = Enum.Parse<TreatyType>(e.TreatyType),
        Title = e.Title,
        Preamble = e.Preamble,
        Articles = JsonSerializer.Deserialize<List<TreatyArticle>>(e.ArticlesJson) ?? new(),
        CounterpartyPlaceholder = e.CounterpartyPlaceholder,
        GoverningLaw = e.GoverningLaw,
        DisputeResolution = e.DisputeResolution,
        TerminationClause = e.TerminationClause,
        DurationYears = e.DurationYears,
        CreatedAt = e.CreatedAtUtc,
        Version = e.Version,
        GenesisAnchorHash = e.GenesisAnchorHash,
        Metadata = JsonSerializer.Deserialize<Dictionary<string, string>>(e.MetadataJson) ?? new()
    };
}

/// <summary>
/// EF-backed IRecognitionEscalationEngine — the generated 20-year plan and all
/// milestone progress are durable. Plan generation still runs through the
/// in-memory engine (deterministic milestone definitions), then the plan +
/// milestone rows are persisted; status updates mutate rows, not a singleton.
/// "Current plan" = most recently persisted plan.
/// </summary>
public class EfRecognitionEscalationEngine : IRecognitionEscalationEngine
{
    private readonly FabricDbContext _db;
    private readonly RecognitionEscalationEngine _generator;
    private readonly ILogger<EfRecognitionEscalationEngine> _logger;

    public EfRecognitionEscalationEngine(
        FabricDbContext db,
        ILogger<EfRecognitionEscalationEngine> logger,
        ILogger<RecognitionEscalationEngine> generatorLogger)
    {
        _db = db;
        _logger = logger;
        _generator = new RecognitionEscalationEngine(generatorLogger);
        _logger.LogInformation("EfRecognitionEscalationEngine initialized - durable escalation state");
    }

    public async Task<RecognitionEscalationPlan> GenerateEscalationPlanAsync(
        DateTime baselineDate,
        CancellationToken ct = default)
    {
        var plan = await _generator.GenerateEscalationPlanAsync(baselineDate, ct);

        _db.TerritorialRecognitionPlans.Add(new TerritorialRecognitionPlanEntity
        {
            PlanId = plan.PlanId,
            PlanName = plan.PlanName,
            TotalDurationYears = plan.TotalDurationYears,
            BaselineDateUtc = plan.BaselineDate,
            GoverningPrinciplesJson = JsonSerializer.Serialize(
                plan.GoverningPrinciples.Select(p => p.ToString()).ToList()),
            GenesisAnchorHash = plan.GenesisAnchorHash,
            CreatedAtUtc = plan.CreatedAt,
            MetadataJson = JsonSerializer.Serialize(plan.Metadata)
        });

        foreach (var m in plan.Milestones)
            _db.TerritorialRecognitionMilestones.Add(ToEntity(plan.PlanId, m));

        await _db.SaveChangesAsync(ct);

        _logger.LogInformation(
            "Persisted recognition escalation plan {PlanId} with {Count} milestones",
            plan.PlanId, plan.Milestones.Count);

        return plan;
    }

    public async Task<RecognitionEscalationPlan?> GetCurrentPlanAsync(
        CancellationToken ct = default)
    {
        var planEntity = await _db.TerritorialRecognitionPlans
            .AsNoTracking()
            .OrderByDescending(p => p.CreatedAtUtc)
            .FirstOrDefaultAsync(ct);

        if (planEntity == null)
            return null;

        var milestones = await _db.TerritorialRecognitionMilestones
            .AsNoTracking()
            .Where(m => m.PlanId == planEntity.PlanId)
            .ToListAsync(ct);

        return ToModel(planEntity, milestones);
    }

    public async Task<RecognitionMilestone> UpdateMilestoneStatusAsync(
        string milestoneId,
        RecognitionStatus status,
        double completionPercentage,
        CancellationToken ct = default)
    {
        var entity = await _db.TerritorialRecognitionMilestones
            .FirstOrDefaultAsync(m => m.MilestoneId == milestoneId, ct)
            ?? throw new InvalidOperationException($"Milestone {milestoneId} not found");

        entity.Status = status.ToString();
        entity.CompletionPercentage = Math.Clamp(completionPercentage, 0, 100);

        if (status == RecognitionStatus.Achieved)
            entity.CompletedDateUtc = DateTime.UtcNow;

        await _db.SaveChangesAsync(ct);

        _logger.LogInformation(
            "Updated milestone {MilestoneId} to {Status} ({Completion}%)",
            milestoneId, status, completionPercentage);

        return ToModel(entity);
    }

    public async Task<List<RecognitionMilestone>> GetMilestonesByPhaseAsync(
        RecognitionPhase phase,
        CancellationToken ct = default)
    {
        var plan = await _db.TerritorialRecognitionPlans
            .AsNoTracking()
            .OrderByDescending(p => p.CreatedAtUtc)
            .FirstOrDefaultAsync(ct);

        if (plan == null)
            return new List<RecognitionMilestone>();

        var phaseName = phase.ToString();
        var entities = await _db.TerritorialRecognitionMilestones
            .AsNoTracking()
            .Where(m => m.PlanId == plan.PlanId && m.Phase == phaseName)
            .OrderBy(m => m.TargetYearOffset)
            .ToListAsync(ct);

        return entities.Select(ToModel).ToList();
    }

    public async Task<RecognitionPhase> GetCurrentPhaseAsync(
        CancellationToken ct = default)
    {
        var plan = await _db.TerritorialRecognitionPlans
            .AsNoTracking()
            .OrderByDescending(p => p.CreatedAtUtc)
            .FirstOrDefaultAsync(ct);

        if (plan == null)
            return RecognitionPhase.Phase1_InternalFormation;

        var achieved = RecognitionStatus.Achieved.ToString();
        var phases = await _db.TerritorialRecognitionMilestones
            .AsNoTracking()
            .Where(m => m.PlanId == plan.PlanId && m.Status == achieved)
            .Select(m => m.Phase)
            .ToListAsync(ct);

        if (phases.Count == 0)
            return RecognitionPhase.Phase1_InternalFormation;

        return phases.Select(Enum.Parse<RecognitionPhase>).OrderByDescending(p => p).First();
    }

    private static TerritorialRecognitionMilestoneEntity ToEntity(
        string planId, RecognitionMilestone m) => new()
    {
        MilestoneId = m.MilestoneId,
        PlanId = planId,
        Phase = m.Phase.ToString(),
        Title = m.Title,
        Description = m.Description,
        ObjectivesJson = JsonSerializer.Serialize(m.Objectives),
        DeliverablesJson = JsonSerializer.Serialize(m.Deliverables),
        TargetYearOffset = m.TargetYearOffset,
        DurationMonths = m.DurationMonths,
        Status = m.Status.ToString(),
        CompletionPercentage = m.CompletionPercentage,
        TargetDateUtc = m.TargetDate,
        CompletedDateUtc = m.CompletedDate,
        GenesisAnchorHash = m.GenesisAnchorHash,
        MetadataJson = JsonSerializer.Serialize(m.Metadata)
    };

    private static RecognitionMilestone ToModel(TerritorialRecognitionMilestoneEntity e) => new()
    {
        MilestoneId = e.MilestoneId,
        Phase = Enum.Parse<RecognitionPhase>(e.Phase),
        Title = e.Title,
        Description = e.Description,
        Objectives = JsonSerializer.Deserialize<List<string>>(e.ObjectivesJson) ?? new(),
        Deliverables = JsonSerializer.Deserialize<List<string>>(e.DeliverablesJson) ?? new(),
        TargetYearOffset = e.TargetYearOffset,
        DurationMonths = e.DurationMonths,
        Status = Enum.Parse<RecognitionStatus>(e.Status),
        CompletionPercentage = e.CompletionPercentage,
        TargetDate = e.TargetDateUtc,
        CompletedDate = e.CompletedDateUtc,
        GenesisAnchorHash = e.GenesisAnchorHash,
        Metadata = JsonSerializer.Deserialize<Dictionary<string, string>>(e.MetadataJson) ?? new()
    };

    private static RecognitionEscalationPlan ToModel(
        TerritorialRecognitionPlanEntity p,
        List<TerritorialRecognitionMilestoneEntity> milestones) => new()
    {
        PlanId = p.PlanId,
        PlanName = p.PlanName,
        TotalDurationYears = p.TotalDurationYears,
        BaselineDate = p.BaselineDateUtc,
        Milestones = milestones
            .OrderBy(m => m.TargetYearOffset)
            .Select(ToModel)
            .ToList(),
        GoverningPrinciples =
            (JsonSerializer.Deserialize<List<string>>(p.GoverningPrinciplesJson) ?? new())
            .Select(Enum.Parse<DiplomaticPrinciple>)
            .ToList(),
        GenesisAnchorHash = p.GenesisAnchorHash,
        CreatedAt = p.CreatedAtUtc,
        Metadata = JsonSerializer.Deserialize<Dictionary<string, string>>(p.MetadataJson) ?? new()
    };
}
