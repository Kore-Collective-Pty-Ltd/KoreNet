using System.Text.Json;
using System.Text.Json.Nodes;
using Microsoft.EntityFrameworkCore;
using UniversalOnboarding.Module.Data;
using UniversalOnboarding.Module.Engines;
using UniversalOnboarding.Module.Entities;

namespace UniversalOnboarding.Module.Services;

/// <summary>
/// Kore Academy integration (§50) — assigns mandatory training by
/// Template + Capability + Module + Role + Jurisdiction, tracks exam
/// progress, and blocks activation until the curriculum is complete.
/// Completion requires a score of 70+; anything less records FAILED.
/// </summary>
public class AcademyService : IScopedService
{
    private static readonly JsonSerializerOptions JsonOpts = new(JsonSerializerDefaults.Web);

    /// <summary>Minimum score accepted for a COMPLETED assignment.</summary>
    public const int PassScore = 70;

    /// <summary>States that still block activation.</summary>
    private static readonly string[] BlockingStates = { "ASSIGNED", "IN_PROGRESS", "FAILED", "EXPIRED" };
    private static readonly string[] TerminalStates = { "COMPLETED", "FAILED", "EXPIRED" };
    private static readonly HashSet<string> ValidStates =
        new(StringComparer.OrdinalIgnoreCase) { "ASSIGNED", "IN_PROGRESS", "COMPLETED", "FAILED", "EXPIRED" };

    /// <summary>Default role per onboarding kind when payload.roles is absent.</summary>
    private static readonly IReadOnlyDictionary<string, string> KindDefaultRole =
        new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase)
        {
            ["BANK"] = "bank_admin",
            ["REGULATOR"] = "compliance_officer",
            ["TENANT"] = "admin",
            ["ENTITY"] = "admin",
            ["KINGDOM"] = "admin",
            ["COUNTRY"] = "admin",
            ["VENDOR"] = "admin",
            ["KORENATION_ENTITY"] = "admin",
            ["USER"] = "default",
            ["BENEFICIARY"] = "default"
        };

    private readonly OnboardingDbContext _db;
    private readonly OnboardingService _onboarding;
    private readonly AuditFabric _audit;
    private readonly AcademyCurriculumEngine _engine = new();

    public AcademyService(OnboardingDbContext db, OnboardingService onboarding, AuditFabric audit)
    {
        _db = db; _onboarding = onboarding; _audit = audit;
    }

    public record TraineeRole(string Role, string TraineeRef);
    public record OutstandingCourse(string Course, string Trainee);
    public record BlockingCheckResult(bool Complete, List<OutstandingCourse> Outstanding, bool AllPassed);
    public record AssignResult(string OnboardingId, int Roles, int Courses, int Assigned, int Skipped);

    /// <summary>
    /// Resolve roles for the application, run the curriculum engine and upsert
    /// assignments (source=template). Idempotent — an existing
    /// (onboarding, trainee, course) row is never duplicated or reset.
    /// </summary>
    public async Task<AssignResult> AssignForOnboardingAsync(
        string onboardingId, string actor, CancellationToken ct = default)
    {
        var app = await _onboarding.RequireAsync(onboardingId, ct);

        var capabilities = TemplateResolver.ParseStringList(app.CapabilitiesJson);
        var modules = TemplateResolver.ParseStringList(app.ModulesJson);
        var roles = ExtractRoles(app);

        var existing = await _db.Set<TrainingAssignmentEntity>()
            .Where(a => a.OnboardingId == app.OnboardingId)
            .Select(a => new { a.TraineeRef, a.CourseKey })
            .ToListAsync(ct);
        var assigned = new HashSet<string>(
            existing.Select(e => Key(e.TraineeRef, e.CourseKey)), StringComparer.OrdinalIgnoreCase);

        var created = 0;
        var courseCount = 0;
        foreach (var entry in roles)
        {
            var courses = _engine.ResolveCourses(entry.Role, capabilities, modules);
            courseCount += courses.Count;
            foreach (var course in courses)
            {
                if (!assigned.Add(Key(entry.TraineeRef, course))) continue;
                _db.Set<TrainingAssignmentEntity>().Add(new TrainingAssignmentEntity
                {
                    OnboardingId = app.OnboardingId,
                    TraineeRef = entry.TraineeRef,
                    Role = AcademyCurriculumEngine.NormalizeRole(entry.Role),
                    CourseKey = course,
                    Source = "template",
                    State = "ASSIGNED",
                    AssignedBy = actor,
                    AssignedAt = DateTime.UtcNow
                });
                created++;
            }
        }

        await _audit.LogAsync("TrainingAssigned", actor, app.CorrelationId,
            app.OnboardingId, app.CandidateTenantId,
            detailJson: JsonSerializer.Serialize(new
            {
                roles = roles.Select(r => r.Role),
                trainees = roles.Select(r => r.TraineeRef).Distinct(),
                assigned = created,
                skipped = courseCount - created
            }, JsonOpts));
        await _db.SaveChangesAsync(ct);
        return new AssignResult(app.OnboardingId, roles.Count, courseCount, created, courseCount - created);
    }

    /// <summary>
    /// Record trainee progress. COMPLETED requires score &gt;= 70 — a lower or
    /// missing score records FAILED instead (fail closed). Terminal states set
    /// completed_at; every change is audited.
    /// </summary>
    public async Task<TrainingAssignmentEntity> RecordProgressAsync(
        Guid assignmentId, string state, int? score, string actor, CancellationToken ct = default)
    {
        var assignment = await _db.Set<TrainingAssignmentEntity>()
            .FirstOrDefaultAsync(a => a.AssignmentId == assignmentId, ct)
            ?? throw new KeyNotFoundException($"Training assignment '{assignmentId}' not found.");

        var target = (state ?? string.Empty).Trim().ToUpperInvariant();
        if (!ValidStates.Contains(target))
            throw new ArgumentException(
                $"Unknown training state '{state}' — expected ASSIGNED|IN_PROGRESS|COMPLETED|FAILED|EXPIRED.");

        var previous = assignment.State;
        if (target == "COMPLETED" && (score is null || score < PassScore))
            target = "FAILED"; // fail closed — sub-pass score can never complete

        assignment.State = target;
        if (score is not null) assignment.Score = score;
        if (TerminalStates.Contains(target))
            assignment.CompletedAt = DateTime.UtcNow;

        var app = await _onboarding.GetAsync(assignment.OnboardingId, ct);
        await _audit.LogAsync(
            TerminalStates.Contains(target) ? "TrainingCompleted" : "TrainingProgress",
            actor, app?.CorrelationId ?? $"COR-{Guid.NewGuid():N}",
            assignment.OnboardingId, app?.CandidateTenantId,
            entityRef: assignment.AssignmentId.ToString(),
            previousState: previous, newState: assignment.State,
            detailJson: JsonSerializer.Serialize(new
            {
                assignment.CourseKey, assignment.TraineeRef, requested = state, score
            }, JsonOpts));
        await _db.SaveChangesAsync(ct);
        return assignment;
    }

    /// <summary>
    /// Pre-activation gate (§50): complete=false while any assignment is
    /// ASSIGNED/IN_PROGRESS/FAILED/EXPIRED. allPassed is true only when every
    /// assignment finished COMPLETED.
    /// </summary>
    public async Task<BlockingCheckResult> BlockingCheckAsync(
        string onboardingId, CancellationToken ct = default)
    {
        var app = await _onboarding.RequireAsync(onboardingId, ct);
        var rows = await _db.Set<TrainingAssignmentEntity>()
            .Where(a => a.OnboardingId == app.OnboardingId)
            .ToListAsync(ct);

        var outstanding = rows
            .Where(a => BlockingStates.Contains(a.State))
            .Select(a => new OutstandingCourse(a.CourseKey, a.TraineeRef))
            .ToList();

        var complete = outstanding.Count == 0;
        var allPassed = complete && rows.All(a => a.State == "COMPLETED");
        return new BlockingCheckResult(complete, outstanding, allPassed);
    }

    /// <summary>Course catalogue (registry.training_courses), ordered by key.</summary>
    public Task<List<TrainingCourseEntity>> CatalogAsync(CancellationToken ct = default)
        => _db.Set<TrainingCourseEntity>()
            .OrderBy(c => c.CourseKey)
            .ToListAsync(ct);

    /// <summary>
    /// Upsert the engine curriculum catalogue into registry.training_courses.
    /// Idempotent — existing course keys are refreshed, never duplicated.
    /// </summary>
    public async Task<int> SeedCatalogAsync(string actor, CancellationToken ct = default)
    {
        var existing = await _db.Set<TrainingCourseEntity>()
            .ToDictionaryAsync(c => c.CourseKey, StringComparer.OrdinalIgnoreCase, ct);

        var added = 0;
        foreach (var def in AcademyCurriculumEngine.Catalog)
        {
            if (existing.TryGetValue(def.CourseKey, out var row))
            {
                row.Title = def.Title;
                row.Domain = def.Domain;
                row.Level = def.Level;
                row.DurationMinutes = def.DurationMinutes;
                row.Active = true;
                row.UpdatedAt = DateTime.UtcNow;
            }
            else
            {
                _db.Set<TrainingCourseEntity>().Add(new TrainingCourseEntity
                {
                    CourseKey = def.CourseKey,
                    Title = def.Title,
                    Domain = def.Domain,
                    Level = def.Level,
                    DurationMinutes = def.DurationMinutes,
                    Active = true
                });
                added++;
            }
        }

        await _audit.LogAsync("TrainingCatalogSeeded", actor, $"COR-{Guid.NewGuid():N}",
            detailJson: JsonSerializer.Serialize(new
            {
                added, updated = AcademyCurriculumEngine.Catalog.Count - added,
                total = AcademyCurriculumEngine.Catalog.Count
            }, JsonOpts));
        await _db.SaveChangesAsync(ct);
        return added;
    }

    /// <summary>All assignments for an onboarding, in assignment order.</summary>
    public Task<List<TrainingAssignmentEntity>> AssignmentsForAsync(
        string onboardingId, CancellationToken ct = default)
        => _db.Set<TrainingAssignmentEntity>()
            .Where(a => a.OnboardingId == onboardingId)
            .OrderBy(a => a.AssignedAt)
            .ToListAsync(ct);

    /// <summary>
    /// Roles come from payload.roles[] — string entries are role names trained
    /// by the application KoreID; object entries may carry
    /// role/name + traineeRef/trainee/upn/koreId. Absent → default by kind.
    /// </summary>
    internal static List<TraineeRole> ExtractRoles(OnboardingApplicationEntity app)
    {
        var roles = new List<TraineeRole>();
        var payload = TemplateResolver.ParseObject(app.PayloadJson);
        if (payload["roles"] is JsonArray arr)
        {
            foreach (var node in arr)
            {
                if (node is JsonValue v && v.TryGetValue<string>(out var name) && !string.IsNullOrWhiteSpace(name))
                    roles.Add(new TraineeRole(name.Trim(), app.KoreId));
                else if (node is JsonObject obj)
                {
                    var role = obj["role"]?.GetValue<string>() ?? obj["name"]?.GetValue<string>();
                    if (string.IsNullOrWhiteSpace(role)) continue;
                    var trainee = obj["traineeRef"]?.GetValue<string>()
                                  ?? obj["trainee"]?.GetValue<string>()
                                  ?? obj["upn"]?.GetValue<string>()
                                  ?? obj["koreId"]?.GetValue<string>()
                                  ?? app.KoreId;
                    roles.Add(new TraineeRole(role.Trim(), trainee.Trim()));
                }
            }
        }

        if (roles.Count == 0)
        {
            var role = KindDefaultRole.TryGetValue(app.Kind, out var r) ? r : "default";
            roles.Add(new TraineeRole(role, app.KoreId));
        }
        return roles;
    }

    private static string Key(string trainee, string course) => $"{trainee}::{course}";
}
