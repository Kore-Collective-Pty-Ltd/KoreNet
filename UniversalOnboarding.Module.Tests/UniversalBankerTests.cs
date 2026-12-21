using UniversalOnboarding.Module.Engines;
using UniversalOnboarding.Module.Entities;
using UniversalOnboarding.Module.Data;
using UniversalOnboarding.Module.Services;
using Microsoft.EntityFrameworkCore;
using UniversalOnboarding.Module.Seeding;
using Xunit;

namespace UniversalOnboarding.Module.Tests;

public class UniversalBankerTests
{
    private static readonly DateTime Now = new(2026, 10, 5, 12, 0, 0, DateTimeKind.Utc);

    private static (BankerOperation Operation, BankerAuthoritySnapshot Snapshot, BankerControlDecision Controls) Authorized()
    {
        var mission = new UniversalBankerMission { TenantId = "tenant-a", State = "Active",
            StartsAt = Now.AddHours(-1), ExpiresAt = Now.AddHours(1), ApprovalEvidenceRef = "evidence:mission" };
        var operation = new BankerOperation("tenant-a", "person", "bank-a", "ZA", "investigator", "settlement",
            "investigate", "Production", "Read", "Universal Settlement", 5, 0m, "ZAR", "correlation", mission.Id);
        var credential = new UniversalBankerCredential { TenantId = "tenant-a", KoreId = "person", Designation = "IKUB",
            Status = "Certified", ValidFrom = Now.AddDays(-1), ExpiresAt = Now.AddYears(1), AssessmentEvidenceRef = "evidence:assessment" };
        var licence = new UniversalBankerLicence { TenantId = "tenant-a", KoreId = "person", Status = "Active",
            ValidFrom = Now.AddDays(-1), ExpiresAt = Now.AddYears(1), RevalidationEvidenceRef = "evidence:licence" };
        var competency = new UniversalBankerCompetency { CredentialId = credential.Id, Endorsement = "Universal Settlement",
            Proficiency = 5, ValidatedAt = Now.AddDays(-1), ExpiresAt = Now.AddYears(1), EvidenceRef = "evidence:competency" };
        var mandate = new UniversalBankerMandate { TenantId = "tenant-a", KoreId = "person", InstitutionRef = "bank-a",
            Jurisdiction = "ZA", Role = "investigator", Status = "Active", MissionId = mission.Id,
            StartsAt = Now.AddHours(-1), ExpiresAt = Now.AddHours(1), ApprovalEvidenceRef = "evidence:mandate" };
        var scope = new UniversalBankerMandateScope { MandateId = mandate.Id, System = "settlement", Action = "investigate",
            Environment = "Production", AccessMode = "Read", Currency = "ZAR", FinancialLimit = 0m };
        var acceptance = new UniversalBankerInstitutionAcceptance { TenantId = "tenant-a", KoreId = "person",
            InstitutionRef = "bank-a", Status = "Approved", StartsAt = Now.AddDays(-1), ExpiresAt = Now.AddYears(1),
            ApprovalEvidenceRef = "evidence:acceptance" };
        var snapshot = new BankerAuthoritySnapshot(credential, licence, competency, mandate, [scope], acceptance, mission);
        var controls = new BankerControlDecision(operation, Now.AddMinutes(1), true, true, true, true, true, true, "CLEAR", "evidence:iam");
        return (operation, snapshot, controls);
    }

    [Fact]
    public void AllAuthorityFactorsAreRequired()
    {
        var fixture = Authorized();
        Assert.True(new UniversalBankerAuthorityEngine().Evaluate(fixture.Operation, fixture.Snapshot, fixture.Controls, Now).Allowed);
        Assert.False(new UniversalBankerAuthorityEngine().Evaluate(fixture.Operation,
            fixture.Snapshot with { Mandate = null }, fixture.Controls, Now).Allowed);
        Assert.False(new UniversalBankerAuthorityEngine().Evaluate(fixture.Operation,
            new BankerAuthoritySnapshot(fixture.Snapshot.Credential, null, null, null, [], null, null), null, Now).Allowed);
    }

    [Theory]
    [InlineData("Suspended")]
    [InlineData("Revoked")]
    [InlineData("Expired")]
    [InlineData("Restricted")]
    [InlineData("Eligible")]
    public void NonActiveLicenceDeniesProduction(string status)
    {
        var fixture = Authorized();
        fixture.Snapshot.Licence!.Status = status;
        Assert.Contains("ACTIVE_LICENCE_REQUIRED", new UniversalBankerAuthorityEngine()
            .Evaluate(fixture.Operation, fixture.Snapshot, fixture.Controls, Now).Denials);
    }

    [Fact]
    public void RevocationAndExpiryAreImmediateWithoutCachedGrants()
    {
        var fixture = Authorized();
        fixture.Snapshot.Mandate!.Status = "Revoked";
        Assert.False(new UniversalBankerAuthorityEngine().Evaluate(fixture.Operation, fixture.Snapshot, fixture.Controls, Now).Allowed);
        fixture.Snapshot.Mandate.Status = "Active";
        fixture.Snapshot.Licence!.ExpiresAt = Now;
        Assert.False(new UniversalBankerAuthorityEngine().Evaluate(fixture.Operation, fixture.Snapshot, fixture.Controls, Now).Allowed);
    }

    [Theory]
    [InlineData("Closed")]
    [InlineData("Requested")]
    [InlineData("Approved")]
    [InlineData("Post-Incident Review")]
    public void NonOperationalMissionRemovesAuthority(string state)
    {
        var fixture = Authorized();
        fixture.Snapshot.Mission!.State = state;
        Assert.Contains("ACTIVE_MISSION_REQUIRED", new UniversalBankerAuthorityEngine()
            .Evaluate(fixture.Operation, fixture.Snapshot, fixture.Controls, Now).Denials);
    }

    [Fact]
    public void CrossBankAndCrossTenantRequestsAreDenied()
    {
        var fixture = Authorized();
        foreach (var operation in new[] { fixture.Operation with { InstitutionRef = "bank-b" },
            fixture.Operation with { TenantId = "tenant-b" }, fixture.Operation with { KoreId = "other" },
            fixture.Operation with { MissionId = Guid.NewGuid() }, fixture.Operation with { Jurisdiction = "GB" } })
            Assert.False(new UniversalBankerAuthorityEngine().Evaluate(operation, fixture.Snapshot,
                fixture.Controls with { Operation = operation }, Now).Allowed);
    }

    [Fact]
    public void IamApprovalAndConflictChecksCannotBeReplayedOrSkipped()
    {
        var fixture = Authorized();
        foreach (var controls in new[] { fixture.Controls with { Rbac = false }, fixture.Controls with { Abac = false },
            fixture.Controls with { SegregationOfDuties = false }, fixture.Controls with { RequiredApproval = false },
            fixture.Controls with { EnvironmentPermission = false }, fixture.Controls with { TransactionPolicy = false },
            fixture.Controls with { ConflictStatus = "REVIEW REQUIRED" }, fixture.Controls with { ExpiresAt = Now },
            fixture.Controls with { Operation = fixture.Operation with { Value = 1m } } })
            Assert.False(new UniversalBankerAuthorityEngine().Evaluate(fixture.Operation, fixture.Snapshot, controls, Now).Allowed);
    }

    [Fact]
    public void ProhibitionOverridesAllowAndExactFinancialLimitIsEnforced()
    {
        var fixture = Authorized();
        fixture.Snapshot.Scopes[0].Prohibited = true;
        Assert.Contains("ACTION_PROHIBITED", new UniversalBankerAuthorityEngine()
            .Evaluate(fixture.Operation, fixture.Snapshot, fixture.Controls, Now).Denials);
        fixture.Snapshot.Scopes[0].Prohibited = false;
        var operation = fixture.Operation with { Value = 0.00000001m };
        Assert.Contains("MANDATE_SCOPE_OR_LIMIT_EXCEEDED", new UniversalBankerAuthorityEngine()
            .Evaluate(operation, fixture.Snapshot, fixture.Controls with { Operation = operation }, Now).Denials);
    }

    [Theory]
    [InlineData("KCUB", false, false)]
    [InlineData("IKUB", true, false)]
    [InlineData("KCUB-TL", true, true)]
    public void CurriculumReusesAcademyWithoutCollapsingDesignations(
        string designation, bool independent, bool command)
    {
        var engine = new UniversalBankerCurriculumEngine();
        var courses = engine.Resolve(designation);
        Assert.Contains("universal-settlement", courses);
        Assert.Contains("banker-authority", courses);
        Assert.Contains("banker-capstone", courses);
        Assert.Equal(independent, courses.Contains("banker-chaos"));
        Assert.Equal(command, courses.Contains("tiger-team-command"));
        Assert.Equal(courses.Count, courses.Distinct().Count());
        Assert.All(courses, key => Assert.Contains(engine.Catalog, course => course.CourseKey == key));
        Assert.All(engine.Catalog, course => Assert.Contains(course.Level, new[] { "foundation", "intermediate", "advanced" }));
    }

    [Fact]
    public async Task PersistedAuthorityIsTenantScopedAndRevocationIsObservedOnNextRead()
    {
        using var db = new OnboardingDbContext(new DbContextOptionsBuilder<OnboardingDbContext>()
            .UseInMemoryDatabase($"banker-{Guid.NewGuid()}").Options);
        var fixture = Authorized();
        db.AddRange(fixture.Snapshot.Credential!, fixture.Snapshot.Licence!, fixture.Snapshot.Competency!,
            fixture.Snapshot.Mandate!, fixture.Snapshot.Mission!, fixture.Snapshot.Acceptance!, fixture.Snapshot.Scopes[0]);
        await db.SaveChangesAsync();
        var service = new UniversalBankerService(db, new AuditFabric(db, new DsmHasher()));
        Assert.True((await service.EvaluateAsync(fixture.Operation, fixture.Controls, Now)).Allowed);
        fixture.Snapshot.Mandate!.Status = "Revoked";
        await db.SaveChangesAsync();
        Assert.False((await service.EvaluateAsync(fixture.Operation, fixture.Controls, Now)).Allowed);
        var otherTenant = fixture.Operation with { TenantId = "tenant-b" };
        Assert.False((await service.EvaluateAsync(otherTenant, fixture.Controls with { Operation = otherTenant }, Now)).Allowed);
        Assert.Equal(3, await db.AuditEvents.CountAsync());
        Assert.Equal(3, await db.LifecycleEvents.CountAsync());
        Assert.All(await db.LifecycleEvents.ToListAsync(), record => Assert.Equal("pending", record.PublishStatus));
    }

    [Fact]
    public void SqlServerModelUsesRowVersionsForeignKeysAndUtcDateConversion()
    {
        using var db = new OnboardingDbContext(new DbContextOptionsBuilder<OnboardingDbContext>()
            .UseSqlServer("Server=localhost;Database=ModelOnly;Integrated Security=true;Encrypt=true").Options);
        foreach (var entity in db.Model.GetEntityTypes().Where(entity => entity.ClrType.Name.StartsWith("UniversalBanker")))
        {
            Assert.Equal("onboarding", entity.GetSchema());
            Assert.True(entity.FindProperty("RowVersion")!.IsConcurrencyToken);
            foreach (var property in entity.GetProperties().Where(property => property.ClrType == typeof(DateTime)))
            {
                Assert.Equal("datetime2", property.GetColumnType());
                var converted = property.GetValueConverter()!.ConvertFromProvider(new DateTime(2026, 10, 5));
                Assert.Equal(DateTimeKind.Utc, ((DateTime)converted!).Kind);
            }
        }
        Assert.NotEmpty(db.Model.FindEntityType(typeof(UniversalBankerMandate))!.GetForeignKeys());
        Assert.NotEmpty(db.Model.FindEntityType(typeof(UniversalBankerCompetency))!.GetForeignKeys());
    }

    [Theory]
    [InlineData("KCUB")]
    [InlineData("IKUB")]
    [InlineData("KCUB-TL")]
    public void CertificationRequiresPracticalAndIndependentHumanReview(string designation)
    {
        var policy = UniversalBankerAssessmentEngine.DefaultPolicy(designation);
        var scores = policy.MinimumScores.ToDictionary(requirement => requirement.Key, requirement => requirement.Value);
        var practical = policy.PracticalChecks.ToDictionary(requirement => requirement, _ => true);
        var reviews = policy.RequiredReviewRoles.Select(role => new BankerAssessmentReview(role, role, true, "evidence:review")).ToArray();
        var engine = new UniversalBankerAssessmentEngine();
        Assert.True(engine.Evaluate(policy, "candidate", scores, practical, reviews, []).EligibleForAward);
        Assert.False(engine.Evaluate(policy, "candidate", scores, practical, [], []).EligibleForAward);
        Assert.False(engine.Evaluate(policy, "candidate", scores, practical, reviews, ["fabricated-confirmation"]).EligibleForAward);
        Assert.False(engine.Evaluate(policy, "candidate", scores, practical,
            reviews.Select(review => review with { ReviewerKoreId = "same-person" }).ToArray(), []).EligibleForAward);
        scores["Capstone"]--;
        Assert.False(engine.Evaluate(policy, "candidate", scores, practical, reviews, []).EligibleForAward);
    }

    private static BankerTransactionEvidence Evidence(string id, string dimension, string state,
        BankerEvidenceLevel level = BankerEvidenceLevel.Authoritative) => new(id, "tenant-a", "bank-a", "transaction",
            dimension, state, level, Now.AddMinutes(-1), "bank-ledger", "core", "ZA", $"evidence:{id}",
            new string('a', 64), true);

    [Fact]
    public void CompletedSettlementDoesNotInventBeneficiaryCredit()
    {
        var truth = new UniversalBankerEvidenceEngine().Project("tenant-a", "transaction", new HashSet<string> { "bank-a" },
            new HashSet<string> { "settlement", "beneficiary" },
            [Evidence("settlement", "Settlement", "Completed"),
             Evidence("beneficiary", "Beneficiary", "Credited", BankerEvidenceLevel.Inferred)], Now, TimeSpan.FromHours(1));
        Assert.True(truth.Dimensions.Single(dimension => dimension.Dimension == "Settlement").Confirmed);
        var beneficiary = truth.Dimensions.Single(dimension => dimension.Dimension == "Beneficiary");
        Assert.Equal("UNKNOWN", beneficiary.State);
        Assert.False(beneficiary.Confirmed);
    }

    [Fact]
    public void ContradictoryEvidenceAndUnsharedInstitutionDataNeverBecomeTruth()
    {
        var truth = new UniversalBankerEvidenceEngine().Project("tenant-a", "transaction", new HashSet<string> { "bank-a" },
            new HashSet<string> { "first", "second", "private" },
            [Evidence("first", "Settlement", "Completed"), Evidence("second", "Settlement", "Failed"),
             Evidence("private", "Beneficiary", "Credited") with { InstitutionRef = "bank-b" }], Now, TimeSpan.FromHours(1));
        Assert.Equal("UNKNOWN", truth.Dimensions.Single(dimension => dimension.Dimension == "Settlement").State);
        Assert.DoesNotContain(truth.Timeline, evidence => evidence.InstitutionRef == "bank-b");
        Assert.Equal("UNKNOWN", truth.Dimensions.Single(dimension => dimension.Dimension == "Beneficiary").State);
    }

    [Fact]
    public void StaleAndDuplicateConflictingEvidenceIsRejected()
    {
        var engine = new UniversalBankerEvidenceEngine();
        var visible = new HashSet<string> { "first" };
        var stale = engine.Project("tenant-a", "transaction", new HashSet<string> { "bank-a" }, visible,
            [Evidence("first", "Settlement", "Completed") with { TimestampUtc = Now.AddDays(-1) }], Now, TimeSpan.FromHours(1));
        Assert.Equal("UNKNOWN", stale.Dimensions.Single(dimension => dimension.Dimension == "Settlement").State);
        var duplicates = engine.Project("tenant-a", "transaction", new HashSet<string> { "bank-a" }, visible,
            [Evidence("first", "Settlement", "Completed"), Evidence("first", "Settlement", "Failed")], Now, TimeSpan.FromHours(1));
        Assert.Equal("UNKNOWN", duplicates.Dimensions.Single(dimension => dimension.Dimension == "Settlement").State);
    }

    [Fact]
    public async Task AcademyAssignmentReusesOnboardingAndIssuesNoProductionAuthority()
    {
        using var db = new OnboardingDbContext(new DbContextOptionsBuilder<OnboardingDbContext>()
            .UseInMemoryDatabase($"banker-academy-{Guid.NewGuid()}").Options);
        db.Capabilities.AddRange(CatalogueSeed.Capabilities());
        db.ModuleCatalog.AddRange(CatalogueSeed.Modules());
        db.Templates.AddRange(CatalogueSeed.Templates());
        await db.SaveChangesAsync();
        var audit = new AuditFabric(db, new DsmHasher());
        var onboarding = new OnboardingService(db, new OnboardingStateMachine(), new TemplateResolver(),
            new CapabilityResolver(), new PolicyEngine(), audit, new RegistryQueryService(db));
        var application = await onboarding.InitiateAsync(new OnboardingService.InitiateRequest(
            "USER", null, "Candidate", "ZA", "admin", null, null, null, null, "assessor"));
        var academy = new UniversalBankerAcademyService(db, onboarding, audit);
        var first = await academy.AssignAsync(application.OnboardingId, "IKUB", "assessor");
        Assert.Equal(new UniversalBankerCurriculumEngine().Resolve("IKUB").Count, first);
        Assert.Equal(0, await academy.AssignAsync(application.OnboardingId, "IKUB", "assessor"));
        Assert.Equal(first, await db.Set<TrainingAssignmentEntity>().CountAsync());
        var registeredCourses = await db.Set<TrainingCourseEntity>().Select(course => course.CourseKey).ToListAsync();
        Assert.All(await db.Set<TrainingAssignmentEntity>().ToListAsync(), assignment => Assert.Contains(assignment.CourseKey, registeredCourses));
        Assert.Equal(0, await db.Set<UniversalBankerCredential>().CountAsync());
        Assert.Equal(0, await db.Set<UniversalBankerMandate>().CountAsync());
        Assert.Equal(0, await db.Set<UniversalBankerLicence>().CountAsync());
    }

    [Fact]
    public void DesiredStateDetectsExcessAndExpiredMissionPermissions()
    {
        var fixture = Authorized();
        var engine = new UniversalBankerDesiredStateEngine();
        var desired = new BankerDesiredPermission(fixture.Operation, Now.AddHours(-1), Now.AddHours(1), "evidence:mandate");
        Assert.Empty(engine.Compare([desired], [fixture.Operation], Now));
        Assert.Single(engine.Compare([desired], [fixture.Operation with { AccessMode = "Write" }], Now));
        Assert.Single(engine.Compare([desired], [fixture.Operation with { InstitutionRef = "bank-b" }], Now));
        Assert.Single(engine.Compare([desired with { ExpiresAt = Now }], [fixture.Operation], Now));
    }

    [Fact]
    public void MissionLifecycleCannotSkipApprovalOrReactivateAfterClosure()
    {
        var engine = new UniversalBankerMissionEngine();
        Assert.Throws<InvalidOperationException>(() => engine.Transition("Requested", "Active", true, Now.AddHours(1), Now));
        Assert.Throws<InvalidOperationException>(() => engine.Transition("Assessed", "Approved", false, Now.AddHours(1), Now));
        Assert.Throws<InvalidOperationException>(() => engine.Transition("Closed", "Active", true, Now.AddHours(1), Now));
        Assert.Throws<InvalidOperationException>(() => engine.Transition("Mobilising", "Active", true, Now, Now));
        Assert.Equal("Active", engine.Transition("Mobilising", "Active", true, Now.AddHours(1), Now));
        Assert.Equal("Closed", engine.Transition("Active", "Closed", false, Now, Now));
    }

    [Fact]
    public void SimulatorIsReproducibleAndNeverClaimsProductionConfirmation()
    {
        var engine = new UniversalBankerSimulationEngine();
        var first = engine.Chaos(777, 4);
        var repeat = engine.Chaos(777, 4);
        Assert.Equal(first.InjectedFaults, repeat.InjectedFaults);
        Assert.Equal(first.Candidate.Events, repeat.Candidate.Events);
        Assert.Equal("Simulation", first.Candidate.Environment);
        Assert.All(first.Candidate.Events, evidence => Assert.StartsWith("simulation://", evidence.EvidenceRef));
        var capstone = engine.Capstone();
        Assert.Contains(capstone.Candidate.Events, evidence => evidence.Stage == "Beneficiary Posting" && evidence.State == "UNKNOWN");
        Assert.Contains(capstone.Candidate.Events, evidence => evidence.Stage == "Retry" && evidence.State == "QueuedDuplicateRisk");
        Assert.Throws<ArgumentOutOfRangeException>(() => engine.Chaos(777, 0));
    }
}