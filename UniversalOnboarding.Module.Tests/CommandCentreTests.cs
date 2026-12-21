using FluentAssertions;
using Microsoft.EntityFrameworkCore;
using UniversalOnboarding.Module.Data;
using UniversalOnboarding.Module.Entities;
using UniversalOnboarding.Module.Services;
using Xunit;

namespace UniversalOnboarding.Module.Tests;

/// <summary>
/// Command Centre surfaces (§61): SuperAdmin estate aggregates, tenant-scoped
/// isolation, failure board, drift board. InMemory EF store verifies query
/// composition only — production store is MSSQL.
/// </summary>
public class CommandCentreTests : IDisposable
{
    private readonly OnboardingDbContext _db;
    private readonly CommandCentreService _svc;

    private static readonly DateTime T0 = new(2026, 1, 1, 0, 0, 0, DateTimeKind.Utc);

    public CommandCentreTests()
    {
        var options = new DbContextOptionsBuilder<OnboardingDbContext>()
            .UseInMemoryDatabase($"command-centre-test-{Guid.NewGuid()}")
            .Options;
        _db = new OnboardingDbContext(options);
        _svc = new CommandCentreService(_db);
        Seed();
    }

    public void Dispose() => _db.Dispose();

    private static OnboardingApplicationEntity App(
        string ob, string kind, string state, string tenant, string risk = "LOW",
        DateTime? updated = null)
        => new()
        {
            OnboardingId = ob, Kind = kind, State = state, CandidateTenantId = tenant,
            RiskTier = risk, EntityName = $"Entity {ob}", WorkflowId = $"WF-{ob}",
            CorrelationId = $"COR-{ob}", KoreId = $"KID-{ob}",
            CreatedAt = T0, UpdatedAt = updated ?? T0
        };

    private static string ManifestWithTopology(string topology)
        => """{"apiVersion":"korenet/v1","kind":"DesiredStateManifest","databases":{"engine":"MSSQL","topology":"TOPO","resources":[]}}""".Replace("TOPO", topology);

    private void Seed()
    {
        // Applications across kinds/states/tenants/risk tiers.
        _db.Applications.AddRange(
            App("OB-1", "TENANT", "ACTIVE", "TEN-A", "LOW"),
            App("OB-2", "BANK", "FAILED", "TEN-A", "HIGH", T0.AddHours(2)),
            App("OB-3", "USER", "STARTED", "TEN-B", "MEDIUM"),
            App("OB-4", "BANK", "REMEDIATION", "TEN-B", "HIGH", T0.AddHours(1)));

        // Approvals: two pending (one per tenant), one decided.
        _db.Approvals.AddRange(
            new OnboardingApprovalEntity { OnboardingId = "OB-1", Subject = "submission", Stage = "compliance", Decision = "PENDING" },
            new OnboardingApprovalEntity { OnboardingId = "OB-3", Subject = "submission", Stage = "risk", Decision = "PENDING" },
            new OnboardingApprovalEntity { OnboardingId = "OB-2", Subject = "submission", Stage = "security", Decision = "APPROVED", DecidedAt = T0 });

        // DSMs — OB-1 has a superseded shared manifest + current dedicated one.
        _db.DesiredStateManifests.AddRange(
            new DesiredStateManifestEntity
            {
                OnboardingId = "OB-1", TenantId = "TEN-A", ManifestId = "DSM-1", Sequence = 1,
                State = "SUPERSEDED", ManifestJson = ManifestWithTopology("shared"),
                Hash = new string('a', 64), CreatedAt = T0
            },
            new DesiredStateManifestEntity
            {
                OnboardingId = "OB-1", TenantId = "TEN-A", ManifestId = "DSM-2", Sequence = 2,
                State = "ACTIVE", ManifestJson = ManifestWithTopology("dedicated"),
                Hash = new string('b', 64), CreatedAt = T0.AddHours(3)
            },
            new DesiredStateManifestEntity
            {
                OnboardingId = "OB-2", TenantId = "TEN-A", ManifestId = "DSM-3", Sequence = 1,
                State = "FAILED", ManifestJson = ManifestWithTopology("database_per_tenant"),
                Hash = new string('c', 64), CreatedAt = T0.AddHours(1)
            });

        // OSMs — two observations for OB-1, one for OB-2 → estate count = 2.
        _db.ObservedStateManifests.AddRange(
            new ObservedStateManifestEntity { OnboardingId = "OB-1", TenantId = "TEN-A", Hash = "h1", ObservedAt = T0 },
            new ObservedStateManifestEntity { OnboardingId = "OB-1", TenantId = "TEN-A", Hash = "h2", ObservedAt = T0.AddHours(1) },
            new ObservedStateManifestEntity { OnboardingId = "OB-2", TenantId = "TEN-A", Hash = "h3", ObservedAt = T0.AddHours(1) });

        // Drift reports — two open (one critical), one resolved/in-sync.
        _db.DriftReports.AddRange(
            new DriftReportEntity
            {
                OnboardingId = "OB-1", DsmId = Guid.NewGuid(), OsmId = Guid.NewGuid(),
                State = "DRIFT_DETECTED", FindingCount = 3, CriticalCount = 2, CreatedAt = T0.AddHours(4)
            },
            new DriftReportEntity
            {
                OnboardingId = "OB-2", DsmId = Guid.NewGuid(), OsmId = Guid.NewGuid(),
                State = "REQUIRES_APPROVAL", FindingCount = 1, CriticalCount = 0, CreatedAt = T0.AddHours(2)
            },
            new DriftReportEntity
            {
                OnboardingId = "OB-1", DsmId = Guid.NewGuid(), OsmId = Guid.NewGuid(),
                State = "IN_SYNC", FindingCount = 0, CriticalCount = 0, CreatedAt = T0
            });

        // Provisioning plans across states.
        _db.ProvisioningPlans.AddRange(
            new ProvisioningPlanEntity { OnboardingId = "OB-1", DsmId = Guid.NewGuid(), State = "APPLIED" },
            new ProvisioningPlanEntity { OnboardingId = "OB-2", DsmId = Guid.NewGuid(), State = "FAILED" },
            new ProvisioningPlanEntity { OnboardingId = "OB-3", DsmId = Guid.NewGuid(), State = "PLANNED" });

        // State events — OB-2 has a trail ending in FAILED with a reason.
        _db.StateEvents.AddRange(
            new OnboardingStateEventEntity
            {
                OnboardingId = "OB-2", FromState = "PROVISIONING", ToState = "FAILED",
                Reason = "preflight blocked", Actor = "engine", TransitionedAt = T0.AddHours(2)
            },
            new OnboardingStateEventEntity
            {
                OnboardingId = "OB-2", FromState = "PLANNING", ToState = "PROVISIONING",
                Reason = "plan approved", Actor = "ops", TransitionedAt = T0.AddHours(1)
            },
            new OnboardingStateEventEntity
            {
                OnboardingId = "OB-4", FromState = "UNDER_REVIEW", ToState = "REMEDIATION",
                Reason = "kyc gap", Actor = "compliance", TransitionedAt = T0.AddHours(1)
            });

        // Change requests — one per tenant.
        _db.ChangeRequests.AddRange(
            new ChangeRequestEntity
            {
                OnboardingId = "OB-1", BaseDsmId = Guid.NewGuid(), Ticket = "CHG-A",
                State = "REQUESTED", RequestedBy = "tenant-admin", CreatedAt = T0, UpdatedAt = T0.AddHours(5)
            },
            new ChangeRequestEntity
            {
                OnboardingId = "OB-3", BaseDsmId = Guid.NewGuid(), Ticket = "CHG-B",
                State = "APPROVED", RequestedBy = "tenant-admin-b", CreatedAt = T0, UpdatedAt = T0
            });

        // Registry rows — deterministic minimal catalogue.
        _db.Templates.AddRange(
            new TemplateEntity { TemplateKey = "tpl-a", Name = "A", Category = "bank", Status = "PUBLISHED" },
            new TemplateEntity { TemplateKey = "tpl-b", Name = "B", Category = "vendor", Status = "DRAFT" });
        _db.Capabilities.Add(new CapabilityEntity { CapabilityKey = "payments", Name = "Payments" });
        _db.ModuleCatalog.AddRange(
            new ModuleCatalogEntity { ModuleKey = "ledger", Name = "Ledger", ProductionStatus = "production" },
            new ModuleCatalogEntity { ModuleKey = "kyc", Name = "KYC", ProductionStatus = "enrichment_queue" });
        _db.Policies.AddRange(
            new PolicyEntity { PolicyKey = "p1", Name = "P1", Enabled = true },
            new PolicyEntity { PolicyKey = "p2", Name = "P2", Enabled = false });
        _db.JurisdictionPacks.Add(new JurisdictionPackEntity { JurisdictionKey = "ZA", Name = "South Africa" });

        // Audit events — 22 tenant-scoped + a few global; tail must take last 20.
        for (var i = 0; i < 22; i++)
        {
            var tenant = i % 2 == 0 ? "TEN-A" : "TEN-B";
            _db.AuditEvents.Add(new AuditEventEntity
            {
                OccurredAt = T0.AddMinutes(i),
                Actor = "tester", Action = $"Action{i}",
                OnboardingId = i % 2 == 0 ? "OB-1" : "OB-3",
                TenantId = tenant, CorrelationId = $"COR-{i}", EventHash = $"h{i}"
            });
        }

        _db.SaveChanges();
    }

    [Fact]
    public async Task SuperAdminSummary_AggregatesEstateCounts()
    {
        var s = await _svc.SuperAdminSummaryAsync();

        s.ApplicationsByKind.Should().BeEquivalentTo(new Dictionary<string, int>
        { ["TENANT"] = 1, ["BANK"] = 2, ["USER"] = 1 });
        s.ApplicationsByState.Should().BeEquivalentTo(new Dictionary<string, int>
        { ["ACTIVE"] = 1, ["FAILED"] = 1, ["STARTED"] = 1, ["REMEDIATION"] = 1 });
        s.ApplicationsByRiskTier.Should().BeEquivalentTo(new Dictionary<string, int>
        { ["LOW"] = 1, ["HIGH"] = 2, ["MEDIUM"] = 1 });

        s.PendingApprovals.Should().Be(2);
        s.DsmsByState.Should().BeEquivalentTo(new Dictionary<string, int>
        { ["SUPERSEDED"] = 1, ["ACTIVE"] = 1, ["FAILED"] = 1 });
        s.LatestOsmCount.Should().Be(2);
        s.DriftOpen.Should().Be(2);
        s.DriftCritical.Should().Be(1);
        s.PlansByState.Should().BeEquivalentTo(new Dictionary<string, int>
        { ["APPLIED"] = 1, ["FAILED"] = 1, ["PLANNED"] = 1 });
        s.Failures.Should().Be(1);
        s.Remediation.Should().Be(1);

        s.Registry.TemplatesByStatus.Should().BeEquivalentTo(new Dictionary<string, int>
        { ["PUBLISHED"] = 1, ["DRAFT"] = 1 });
        s.Registry.Capabilities.Should().Be(1);
        s.Registry.ModulesByProductionStatus.Should().BeEquivalentTo(new Dictionary<string, int>
        { ["production"] = 1, ["enrichment_queue"] = 1 });
        s.Registry.PoliciesEnabled.Should().Be(1);
        s.Registry.Jurisdictions.Should().Be(1);

        // Latest manifest per onboarding: OB-1 → dedicated (seq 2), OB-2 → database_per_tenant.
        s.MssqlEstate.ManifestsScanned.Should().Be(3);
        s.MssqlEstate.DbTopologyDistribution.Should().BeEquivalentTo(new Dictionary<string, int>
        { ["dedicated"] = 1, ["database_per_tenant"] = 1 });

        s.RecentAudit.Should().HaveCount(20);
        s.RecentAudit.Select(a => a.Action).First().Should().Be("Action21");
        s.RecentAudit.Should().BeInDescendingOrder(a => a.OccurredAt);
    }

    [Fact]
    public async Task TenantSummary_IsolatesTenantData()
    {
        var a = await _svc.TenantSummaryAsync("TEN-A");
        var b = await _svc.TenantSummaryAsync("TEN-B");

        // TEN-A sees only its own applications (OB-1 TENANT/ACTIVE, OB-2 BANK/FAILED).
        a.ApplicationsByKind.Should().BeEquivalentTo(new Dictionary<string, int>
        { ["TENANT"] = 1, ["BANK"] = 1 });
        a.ApplicationsByState.Should().BeEquivalentTo(new Dictionary<string, int>
        { ["ACTIVE"] = 1, ["FAILED"] = 1 });
        a.PendingApprovals.Should().Be(1);   // OB-1 compliance pending; OB-3 belongs to TEN-B.

        // Current DSM = latest for the tenant (seq 2, ACTIVE).
        a.CurrentDsm.Should().NotBeNull();
        a.CurrentDsm!.ManifestId.Should().Be("DSM-2");
        a.CurrentDsm.Sequence.Should().Be(2);
        a.CurrentDsm.State.Should().Be("ACTIVE");

        // Open drift scoped to TEN-A applications only.
        a.OpenDrift.Should().HaveCount(2); // OB-1 DRIFT_DETECTED + OB-2 REQUIRES_APPROVAL
        a.OpenDrift.Should().OnlyContain(d => d.CandidateTenantId == "TEN-A");

        a.ChangeRequestsByState.Should().BeEquivalentTo(new Dictionary<string, int> { ["REQUESTED"] = 1 });
        a.RecentChangeRequests.Should().ContainSingle(c => c.Ticket == "CHG-A");

        a.RecentAudit.Should().OnlyContain(e => e.TenantId == "TEN-A");
        a.RecentAudit.Should().HaveCount(11); // even-indexed events of 22.

        // TEN-B is fully isolated.
        b.ApplicationsByKind.Should().BeEquivalentTo(new Dictionary<string, int>
        { ["USER"] = 1, ["BANK"] = 1 });
        b.ApplicationsByState.Should().BeEquivalentTo(new Dictionary<string, int>
        { ["STARTED"] = 1, ["REMEDIATION"] = 1 });
        b.PendingApprovals.Should().Be(1); // OB-3 risk pending.
        b.CurrentDsm.Should().BeNull();    // no DSMs for TEN-B.
        b.OpenDrift.Should().BeEmpty();
        b.ChangeRequestsByState.Should().BeEquivalentTo(new Dictionary<string, int> { ["APPROVED"] = 1 });
        b.RecentAudit.Should().OnlyContain(e => e.TenantId == "TEN-B");
    }

    [Fact]
    public async Task TenantSummary_FailsClosed_OnBlankTenant()
    {
        var act = () => _svc.TenantSummaryAsync("  ");
        await act.Should().ThrowAsync<ArgumentException>();
    }

    [Fact]
    public async Task FailingCases_ListFailingAppsWithLastEvent()
    {
        var cases = await _svc.FailingCasesAsync();

        // OB-2 (FAILED, updated latest) then OB-4 (REMEDIATION); ACTIVE/STARTED excluded.
        cases.Should().HaveCount(2);
        cases.Select(c => c.OnboardingId).Should().Equal("OB-2", "OB-4");

        var failed = cases[0];
        failed.State.Should().Be("FAILED");
        failed.LastToState.Should().Be("FAILED");
        failed.LastFromState.Should().Be("PROVISIONING");
        failed.LastReason.Should().Be("preflight blocked");
        failed.LastActor.Should().Be("engine");
        failed.LastTransitionAt.Should().Be(T0.AddHours(2));

        var remediation = cases[1];
        remediation.State.Should().Be("REMEDIATION");
        remediation.LastReason.Should().Be("kyc gap");
    }

    [Fact]
    public async Task DriftBoard_ShowsOpenOnly_JoinedToApplication()
    {
        var board = await _svc.DriftBoardAsync();

        board.Should().HaveCount(2); // DRIFT_DETECTED + REQUIRES_APPROVAL; IN_SYNC excluded.
        board.Select(b => b.State).Should().OnlyContain(s => s == "DRIFT_DETECTED" || s == "REQUIRES_APPROVAL");

        // Ordered critical-first.
        board[0].OnboardingId.Should().Be("OB-1");
        board[0].CriticalCount.Should().Be(2);
        board[0].EntityName.Should().Be("Entity OB-1");
        board[0].Kind.Should().Be("TENANT");
        board[0].CandidateTenantId.Should().Be("TEN-A");

        board[1].OnboardingId.Should().Be("OB-2");
        board[1].EntityName.Should().Be("Entity OB-2");
        board[1].Kind.Should().Be("BANK");
    }
}
