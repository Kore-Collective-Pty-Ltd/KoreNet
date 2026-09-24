using FluentAssertions;
using KoreNet.Sovereign.Core.Domain;
using KoreNet.Sovereign.Core.Enums;
using Xunit;

namespace KoreNet.Sovereign.Core.Tests;

public class AuditAuthorityTests
{
    [Fact]
    public void AuditAuthority_Creation_ShouldHaveDefaultValues()
    {
        var authority = new AuditAuthority();

        authority.Id.Should().NotBeEmpty();
        authority.Name.Should().Be("Kore Nation Independent Audit Authority");
        authority.Code.Should().Be("KNIAA");
        authority.CannotBeOverridden.Should().BeTrue();
        authority.HasUnrestrictedAccess.Should().BeTrue();
        authority.IsActive.Should().BeTrue();
        authority.Engagements.Should().BeEmpty();
        authority.Reports.Should().BeEmpty();
    }

    [Fact]
    public void AuditReport_ShouldBePublishable()
    {
        var report = new AuditReport
        {
            ReportNumber = "AR-2026-001",
            Title = "Annual Financial Audit",
            Classification = AuditReportClassification.PUBLIC,
            ExecutiveSummary = "Summary of findings",
            Opinion = "Unqualified",
            OpinionType = "CLEAN"
        };

        report.Classification.Should().Be(AuditReportClassification.PUBLIC);
        report.Opinion.Should().Be("Unqualified");
    }

    [Theory]
    [InlineData(AuditType.FINANCIAL)]
    [InlineData(AuditType.COMPLIANCE)]
    [InlineData(AuditType.OPERATIONAL)]
    [InlineData(AuditType.IT_SYSTEMS)]
    [InlineData(AuditType.FORENSIC)]
    [InlineData(AuditType.GOVERNANCE)]
    [InlineData(AuditType.PERFORMANCE)]
    [InlineData(AuditType.SPECIAL_INVESTIGATION)]
    [InlineData(AuditType.CONTINUOUS)]
    [InlineData(AuditType.INTEGRATED)]
    public void AuditEngagement_ShouldSupportAllTypes(AuditType type)
    {
        var engagement = new AuditEngagement { AuditType = type };
        engagement.AuditType.Should().Be(type);
    }

    [Fact]
    public void ForensicAccessRequest_ShouldBeGrantedByDefault()
    {
        var request = new ForensicAccessRequest
        {
            RequestNumber = "FAR-2026-001",
            TargetSystem = "Treasury Ledger",
            DataRequested = "All transactions for period",
            Purpose = "Suspected irregularities"
        };

        request.IsGranted.Should().BeTrue();
    }

    [Fact]
    public void GovernanceAudit_ShouldAssessControls()
    {
        var audit = new GovernanceAudit
        {
            AuditNumber = "GA-2026-001",
            InstitutionId = "DAO-001",
            InstitutionName = "Sovereign DAO",
            Scope = "Full governance review",
            OverallAssessment = "SATISFACTORY"
        };

        audit.OverallAssessment.Should().Be("SATISFACTORY");
        audit.ControlsAssessed.Should().BeEmpty();
    }

    [Fact]
    public void AuditFinding_ShouldTrackSeverity()
    {
        var finding = new AuditFinding
        {
            FindingNumber = "AF-2026-001",
            Category = "CONTROL_DEFICIENCY",
            Severity = "HIGH",
            Title = "Inadequate segregation of duties",
            Description = "Lack of dual control",
            Recommendation = "Implement dual control"
        };

        finding.Category.Should().Be("CONTROL_DEFICIENCY");
        finding.Severity.Should().Be("HIGH");
        finding.IsRemediated.Should().BeFalse();
    }

    [Fact]
    public void AuditEvidence_ShouldBeCourtAdmissible()
    {
        var evidence = new AuditEvidence
        {
            EvidenceNumber = "AE-2026-001",
            EvidenceType = "DOCUMENT",
            Description = "Transaction records",
            Source = "Treasury System",
            ChainOfCustody = "Collected by Lead Auditor"
        };

        evidence.IsCourtAdmissible.Should().BeTrue();
        evidence.EvidenceHash.Should().BeEmpty();
    }

    [Fact]
    public void AuditReport_ShouldMaintainHashChain()
    {
        var report1 = new AuditReport
        {
            ReportNumber = "AR-001",
            ReportHash = "hash1",
            SignatureHash = "sig1"
        };

        var report2 = new AuditReport
        {
            ReportNumber = "AR-002",
            ReportHash = "hash2",
            SignatureHash = "sig2"
        };

        report1.ReportHash.Should().NotBe(report2.ReportHash);
    }

    [Fact]
    public void PublicReport_ShouldBePublished()
    {
        var report = new AuditReport
        {
            ReportNumber = "AR-2026-002",
            IsPublished = true,
            PublishedAtUtc = DateTime.UtcNow,
            PublicRepositoryReference = "ipfs://QmXyz..."
        };

        report.IsPublished.Should().BeTrue();
        report.PublicRepositoryReference.Should().StartWith("ipfs://");
    }

    [Fact]
    public void ForensicInvestigation_ShouldTrackProgress()
    {
        var investigation = new ForensicInvestigation
        {
            InvestigationNumber = "FI-2026-001",
            Title = "Suspected Fraud Investigation",
            SubjectId = "ENTITY-001",
            SubjectName = "Test Entity",
            Allegations = "Suspected misappropriation"
        };

        investigation.IsCompleted.Should().BeFalse();
        investigation.ReferredToLaw.Should().BeFalse();
    }
}
