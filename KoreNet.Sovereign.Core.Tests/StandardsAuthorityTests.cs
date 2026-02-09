using FluentAssertions;
using KoreNet.Sovereign.Core.Domain;
using KoreNet.Sovereign.Core.Enums;
using Xunit;
using System.Security.Cryptography;

namespace KoreNet.Sovereign.Core.Tests;

public class StandardsAuthorityTests
{
    [Fact]
    public void StandardsAuthority_Creation_ShouldHaveDefaultValues()
    {
        var authority = new StandardsAuthority();

        authority.Id.Should().NotBeEmpty();
        authority.Name.Should().Be("Kore Nation Standards & Certification Authority");
        authority.Code.Should().Be("KNSCA");
        authority.IsActive.Should().BeTrue();
        authority.Standards.Should().BeEmpty();
        authority.Certifications.Should().BeEmpty();
        authority.Accreditations.Should().BeEmpty();
    }

    [Fact]
    public void Standard_ShouldDefineRequirements()
    {
        var standard = new Standard
        {
            StandardCode = "STD-001",
            StandardName = "Financial Reporting Standard",
            Type = StandardType.REPORTING,
            Version = "1.0",
            EffectiveDateUtc = DateTime.UtcNow,
            IsMandatory = true
        };

        standard.Type.Should().Be(StandardType.REPORTING);
        standard.IsMandatory.Should().BeTrue();
        standard.IsActive.Should().BeTrue();
    }

    [Theory]
    [InlineData(StandardType.TECHNICAL)]
    [InlineData(StandardType.OPERATIONAL)]
    [InlineData(StandardType.SECURITY)]
    [InlineData(StandardType.COMPLIANCE)]
    [InlineData(StandardType.INTEROPERABILITY)]
    [InlineData(StandardType.DATA)]
    [InlineData(StandardType.REPORTING)]
    [InlineData(StandardType.GOVERNANCE)]
    [InlineData(StandardType.RISK_MANAGEMENT)]
    [InlineData(StandardType.ENVIRONMENTAL)]
    public void Standard_ShouldSupportAllTypes(StandardType type)
    {
        var standard = new Standard { Type = type };
        standard.Type.Should().Be(type);
    }

    [Fact]
    public void Certification_ShouldTrackStatus()
    {
        var certification = new Certification
        {
            CertificationNumber = "CERT-2026-001",
            StandardId = new Guid(RandomNumberGenerator.GetBytes(16)),
            CertifiedEntityId = "ENTITY-001",
            CertifiedEntityName = "Test Entity",
            Status = CertificationStatus.CERTIFIED,
            CertificationDateUtc = DateTime.UtcNow,
            ExpiryDateUtc = DateTime.UtcNow.AddYears(1)
        };

        certification.Status.Should().Be(CertificationStatus.CERTIFIED);
        certification.ExpiryDateUtc.Should().BeAfter(certification.CertificationDateUtc!.Value);
    }

    [Theory]
    [InlineData(CertificationStatus.PENDING)]
    [InlineData(CertificationStatus.IN_PROGRESS)]
    [InlineData(CertificationStatus.CERTIFIED)]
    [InlineData(CertificationStatus.CONDITIONAL)]
    [InlineData(CertificationStatus.DENIED)]
    [InlineData(CertificationStatus.SUSPENDED)]
    [InlineData(CertificationStatus.REVOKED)]
    [InlineData(CertificationStatus.EXPIRED)]
    [InlineData(CertificationStatus.RECERTIFICATION_REQUIRED)]
    public void Certification_ShouldSupportAllStatuses(CertificationStatus status)
    {
        var certification = new Certification { Status = status };
        certification.Status.Should().Be(status);
    }

    [Fact]
    public void AuditorAccreditation_ShouldTrackQualifications()
    {
        var accreditation = new AuditorAccreditation
        {
            AccreditationNumber = "ACC-2026-001",
            AuditorId = "AUDITOR-001",
            AuditorName = "Test Auditor Firm",
            Status = CertificationStatus.CERTIFIED,
            AccreditedDateUtc = DateTime.UtcNow,
            ExpiryDateUtc = DateTime.UtcNow.AddYears(3)
        };

        accreditation.Status.Should().Be(CertificationStatus.CERTIFIED);
        accreditation.Qualifications.Should().BeEmpty();
    }

    [Fact]
    public void ConformityAssessment_ShouldRecordResults()
    {
        var assessment = new ConformityAssessment
        {
            AssessmentNumber = "CA-2026-001",
            StandardId = new Guid(RandomNumberGenerator.GetBytes(16)),
            AssessedEntityId = "ENTITY-001",
            AssessedEntityName = "Test Entity",
            OverallConclusion = "CONFORMANT",
            IsConformant = true
        };

        assessment.OverallConclusion.Should().Be("CONFORMANT");
        assessment.IsConformant.Should().BeTrue();
    }

    [Fact]
    public void StandardRequirement_ShouldDefineCriteria()
    {
        var requirement = new StandardRequirement
        {
            RequirementCode = "REQ-001",
            Title = "Data Protection",
            Description = "All data must be encrypted",
            Criteria = "AES-256 encryption required",
            IsMandatory = true
        };

        requirement.IsMandatory.Should().BeTrue();
        requirement.Criteria.Should().NotBeNullOrEmpty();
    }

    [Fact]
    public void CertificationCondition_ShouldTrackCompliance()
    {
        var condition = new CertificationCondition
        {
            ConditionCode = "COND-001",
            Description = "Implement additional controls",
            DeadlineUtc = DateTime.UtcNow.AddMonths(3),
            IsMet = false
        };

        condition.IsMet.Should().BeFalse();
        condition.DeadlineUtc.Should().BeAfter(DateTime.UtcNow);
    }

    [Fact]
    public void CertificationAudit_ShouldRecordFindings()
    {
        var audit = new CertificationAudit
        {
            AuditType = "SURVEILLANCE",
            AuditDateUtc = DateTime.UtcNow,
            AuditorId = "AUDITOR-001",
            AuditorName = "Test Auditor",
            Findings = "No major issues found",
            Conclusion = "Certification maintained",
            CertificationMaintained = true
        };

        audit.CertificationMaintained.Should().BeTrue();
        audit.Conclusion.Should().NotBeNullOrEmpty();
    }
}
