using System.Text.Json;
using Microsoft.EntityFrameworkCore;
using UniversalOnboarding.Module.Data;
using UniversalOnboarding.Module.Engines;
using UniversalOnboarding.Module.Entities;

namespace UniversalOnboarding.Module.Services;

public sealed class UniversalBankerAcademyService(
    OnboardingDbContext db, OnboardingService onboarding, AuditFabric audit) : IScopedService
{
    public async Task<int> AssignAsync(string onboardingId, string designation, string actor,
        CancellationToken cancellationToken = default)
    {
        if (string.IsNullOrWhiteSpace(actor)) throw new ArgumentException("An accountable actor is required.", nameof(actor));
        var application = await onboarding.RequireAsync(onboardingId, cancellationToken);
        if (string.IsNullOrWhiteSpace(application.KoreId)) throw new InvalidOperationException("Onboarding KoreID is required.");
        var curriculum = new UniversalBankerCurriculumEngine();
        var required = curriculum.Resolve(designation);
        var catalogue = await db.Set<TrainingCourseEntity>().ToDictionaryAsync(course => course.CourseKey, cancellationToken);
        foreach (var definition in curriculum.Catalog)
            if (!catalogue.ContainsKey(definition.CourseKey))
                db.Set<TrainingCourseEntity>().Add(new TrainingCourseEntity
                {
                    CourseKey = definition.CourseKey, Title = definition.Title, Domain = definition.Domain,
                    Level = definition.Level, DurationMinutes = definition.DurationMinutes
                });
        var existing = await db.Set<TrainingAssignmentEntity>()
            .Where(assignment => assignment.OnboardingId == application.OnboardingId && assignment.TraineeRef == application.KoreId)
            .Select(assignment => assignment.CourseKey).ToListAsync(cancellationToken);
        var created = 0;
        foreach (var courseKey in required.Except(existing, StringComparer.Ordinal))
        {
            db.Set<TrainingAssignmentEntity>().Add(new TrainingAssignmentEntity
            {
                OnboardingId = application.OnboardingId, TraineeRef = application.KoreId, Role = designation,
                CourseKey = courseKey, Source = "role", AssignedBy = actor
            });
            created++;
        }
        var payload = JsonSerializer.Serialize(new
        {
            eventType = "banker.curriculum.assigned", application.CorrelationId,
            causationId = application.CorrelationId, timestampUtc = DateTime.UtcNow,
            application.OnboardingId, application.KoreId, designation, created,
            certificationIssued = false, authorityGranted = false
        });
        await audit.LogAsync("BankerCurriculumAssigned", actor, application.CorrelationId,
            application.OnboardingId, application.CandidateTenantId, detailJson: payload, ct: cancellationToken);
        db.LifecycleEvents.Add(new LifecycleEventEntity
        {
            EventType = "banker.curriculum.assigned", OnboardingId = application.OnboardingId,
            TenantId = application.CandidateTenantId, CorrelationId = application.CorrelationId, PayloadJson = payload
        });
        await db.SaveChangesAsync(cancellationToken);
        return created;
    }
}