namespace KoreNet.Correspondent.Tests;

using KoreNet.Correspondent.Domain.Enums;
using KoreNet.Correspondent.Domain.Models;
using KoreNet.Correspondent.Infrastructure.Services;
using Xunit;

public sealed class ConnectorCertificationTests
{
    [Fact]
    public void Evaluate_PerfectScores_ReturnsCertified()
    {
        var input = new ConnectorEvaluationInput
        {
            ConnectorId = "connector-001",
            EvidenceScore = 20,
            ReasonCodesScore = 20,
            ReversalScore = 20,
            IsoScore = 20,
            AuditExportScore = 20
        };

        var result = ConnectorCertificationService.Evaluate(input);

        Assert.Equal(100, result.TotalScore);
        Assert.Equal(ConnectorCertificationStatus.CERTIFIED, result.Status);
    }

    [Fact]
    public void Evaluate_ExactThreshold80_ReturnsCertified()
    {
        var input = new ConnectorEvaluationInput
        {
            ConnectorId = "connector-002",
            EvidenceScore = 16,
            ReasonCodesScore = 16,
            ReversalScore = 16,
            IsoScore = 16,
            AuditExportScore = 16
        };

        var result = ConnectorCertificationService.Evaluate(input);

        Assert.Equal(80, result.TotalScore);
        Assert.Equal(ConnectorCertificationStatus.CERTIFIED, result.Status);
    }

    [Fact]
    public void Evaluate_BelowThreshold79_ReturnsPending()
    {
        var input = new ConnectorEvaluationInput
        {
            ConnectorId = "connector-003",
            EvidenceScore = 15,
            ReasonCodesScore = 16,
            ReversalScore = 16,
            IsoScore = 16,
            AuditExportScore = 16
        };

        var result = ConnectorCertificationService.Evaluate(input);

        Assert.Equal(79, result.TotalScore);
        Assert.Equal(ConnectorCertificationStatus.PENDING, result.Status);
    }

    [Fact]
    public void Evaluate_AllZeros_ReturnsPending()
    {
        var input = new ConnectorEvaluationInput
        {
            ConnectorId = "connector-004",
            EvidenceScore = 0,
            ReasonCodesScore = 0,
            ReversalScore = 0,
            IsoScore = 0,
            AuditExportScore = 0
        };

        var result = ConnectorCertificationService.Evaluate(input);

        Assert.Equal(0, result.TotalScore);
        Assert.Equal(ConnectorCertificationStatus.PENDING, result.Status);
    }

    [Fact]
    public void Evaluate_ScoresClampedToMax20()
    {
        var input = new ConnectorEvaluationInput
        {
            ConnectorId = "connector-005",
            EvidenceScore = 25,
            ReasonCodesScore = 30,
            ReversalScore = 25,
            IsoScore = 25,
            AuditExportScore = 25
        };

        var result = ConnectorCertificationService.Evaluate(input);

        Assert.Equal(20, result.EvidenceScore);
        Assert.Equal(20, result.ReasonCodesScore);
        Assert.Equal(20, result.ReversalScore);
        Assert.Equal(20, result.IsoScore);
        Assert.Equal(20, result.AuditExportScore);
        Assert.Equal(100, result.TotalScore);
    }

    [Fact]
    public void Evaluate_NegativeScoresClampedToZero()
    {
        var input = new ConnectorEvaluationInput
        {
            ConnectorId = "connector-006",
            EvidenceScore = -5,
            ReasonCodesScore = 20,
            ReversalScore = 20,
            IsoScore = 20,
            AuditExportScore = 20
        };

        var result = ConnectorCertificationService.Evaluate(input);

        Assert.Equal(0, result.EvidenceScore);
        Assert.Equal(80, result.TotalScore);
        Assert.Equal(ConnectorCertificationStatus.CERTIFIED, result.Status);
    }

    [Fact]
    public void Evaluate_SetsConnectorId()
    {
        var input = new ConnectorEvaluationInput
        {
            ConnectorId = "my-special-connector",
            EvidenceScore = 10,
            ReasonCodesScore = 10,
            ReversalScore = 10,
            IsoScore = 10,
            AuditExportScore = 10
        };

        var result = ConnectorCertificationService.Evaluate(input);

        Assert.Equal("my-special-connector", result.ConnectorId);
    }
}
