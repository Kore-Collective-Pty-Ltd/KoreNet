namespace KoreNet.Connectors.Certification.Tests;

using KoreNet.Ops.Domain.Enums;
using KoreNet.Ops.Domain.Models;
using KoreNet.Ops.Domain.Services;
using Xunit;

public sealed class EvidenceContractEnforcementTests
{
    private readonly PostingEvidenceEvaluator _evaluator = new();

    [Fact]
    public void No_Evidence_Items_Returns_Failed_With_Evidence_Missing()
    {
        var evidence = new PostingEvidence
        {
            TransactionId = "txn-001",
            KoreId = "kore-001",
            CorrelationId = "corr-001",
            Timestamp = DateTimeOffset.UtcNow,
            Items = new List<EvidenceItem>()
        };

        var result = _evaluator.Evaluate(evidence);

        Assert.Equal(PostingStatus.FAILED, result.Status);
        Assert.Equal(ReasonCode.EVIDENCE_MISSING, result.Reason);
    }

    [Fact]
    public void Incomplete_Evidence_Without_Reason_Artifact_Returns_Failed()
    {
        var evidence = new PostingEvidence
        {
            TransactionId = "txn-002",
            KoreId = "kore-002",
            CorrelationId = "corr-002",
            Timestamp = DateTimeOffset.UtcNow,
            Items = new List<EvidenceItem>
            {
                new()
                {
                    Name = "MT103",
                    Category = "SWIFT",
                    IsPresent = true,
                    IsValid = true,
                    IsExpired = false
                },
                new()
                {
                    Name = "BankACK",
                    Category = "Confirmation",
                    IsPresent = false,
                    IsValid = false,
                    IsExpired = false,
                    ReasonArtifact = null
                }
            }
        };

        var result = _evaluator.Evaluate(evidence);

        Assert.Equal(PostingStatus.FAILED, result.Status);
        Assert.Equal(ReasonCode.EVIDENCE_INCOMPLETE, result.Reason);
    }

    [Fact]
    public void Incomplete_Evidence_With_Reason_Artifact_Returns_Held()
    {
        var evidence = new PostingEvidence
        {
            TransactionId = "txn-003",
            KoreId = "kore-003",
            CorrelationId = "corr-003",
            Timestamp = DateTimeOffset.UtcNow,
            Items = new List<EvidenceItem>
            {
                new()
                {
                    Name = "MT103",
                    Category = "SWIFT",
                    IsPresent = true,
                    IsValid = true,
                    IsExpired = false
                },
                new()
                {
                    Name = "BankACK",
                    Category = "Confirmation",
                    IsPresent = false,
                    IsValid = false,
                    IsExpired = false,
                    ReasonArtifact = "Pending correspondent bank response, ETA 2h"
                }
            }
        };

        var result = _evaluator.Evaluate(evidence);

        Assert.Equal(PostingStatus.HELD, result.Status);
        Assert.Equal(ReasonCode.EVIDENCE_INCOMPLETE, result.Reason);
    }

    [Fact]
    public void Complete_Valid_Evidence_Returns_Posted()
    {
        var evidence = new PostingEvidence
        {
            TransactionId = "txn-004",
            KoreId = "kore-004",
            CorrelationId = "corr-004",
            Timestamp = DateTimeOffset.UtcNow,
            Items = new List<EvidenceItem>
            {
                new()
                {
                    Name = "MT103",
                    Category = "SWIFT",
                    IsPresent = true,
                    IsValid = true,
                    IsExpired = false,
                    Hash = "sha256:abc123"
                },
                new()
                {
                    Name = "BankACK",
                    Category = "Confirmation",
                    IsPresent = true,
                    IsValid = true,
                    IsExpired = false,
                    Hash = "sha256:def456"
                }
            }
        };

        var result = _evaluator.Evaluate(evidence);

        Assert.Equal(PostingStatus.POSTED, result.Status);
        Assert.Equal(ReasonCode.NONE, result.Reason);
    }

    [Fact]
    public void Expired_Evidence_Returns_Failed_With_Evidence_Expired()
    {
        var evidence = new PostingEvidence
        {
            TransactionId = "txn-005",
            KoreId = "kore-005",
            CorrelationId = "corr-005",
            Timestamp = DateTimeOffset.UtcNow,
            Items = new List<EvidenceItem>
            {
                new()
                {
                    Name = "MT103",
                    Category = "SWIFT",
                    IsPresent = true,
                    IsValid = true,
                    IsExpired = true,
                    ExpiresAt = DateTimeOffset.UtcNow.AddHours(-1)
                }
            }
        };

        var result = _evaluator.Evaluate(evidence);

        Assert.Equal(PostingStatus.FAILED, result.Status);
        Assert.Equal(ReasonCode.EVIDENCE_EXPIRED, result.Reason);
    }
}
