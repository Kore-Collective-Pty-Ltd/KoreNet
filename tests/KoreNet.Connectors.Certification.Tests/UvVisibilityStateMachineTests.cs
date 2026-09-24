namespace KoreNet.Connectors.Certification.Tests;

using KoreNet.Ops.Domain.Enums;
using KoreNet.Ops.Domain.Exceptions;
using KoreNet.Ops.Domain.Models;
using Xunit;

public sealed class UvVisibilityStateMachineTests
{
    [Fact]
    public void Valid_Forward_Transition_Chain_Succeeds()
    {
        var record = new UvVisibilityRecord
        {
            KoreId = "kore-001",
            TransactionId = "txn-001"
        };

        var evidence = MakePostedEvidence("txn-001", "kore-001");

        record.TransitionTo(UvVisibilityState.VISIBLE, evidence);
        Assert.Equal(UvVisibilityState.VISIBLE, record.CurrentState);

        record.TransitionTo(UvVisibilityState.DEPENDABLE, evidence);
        Assert.Equal(UvVisibilityState.DEPENDABLE, record.CurrentState);

        record.TransitionTo(UvVisibilityState.AVAILABLE, evidence);
        Assert.Equal(UvVisibilityState.AVAILABLE, record.CurrentState);

        record.TransitionTo(UvVisibilityState.SPENDABLE, evidence);
        Assert.Equal(UvVisibilityState.SPENDABLE, record.CurrentState);

        Assert.Equal(4, record.TransitionHistory.Count);
    }

    [Fact]
    public void Illegal_Skip_Transition_Throws_Exception()
    {
        var record = new UvVisibilityRecord
        {
            KoreId = "kore-002",
            TransactionId = "txn-002"
        };

        var evidence = MakePostedEvidence("txn-002", "kore-002");

        Assert.Throws<IllegalStateTransitionException>(() =>
            record.TransitionTo(UvVisibilityState.SPENDABLE, evidence));
    }

    [Fact]
    public void Illegal_Backward_Transition_Throws_Exception()
    {
        var record = new UvVisibilityRecord
        {
            KoreId = "kore-003",
            TransactionId = "txn-003"
        };

        var evidence = MakePostedEvidence("txn-003", "kore-003");

        record.TransitionTo(UvVisibilityState.VISIBLE, evidence);
        record.TransitionTo(UvVisibilityState.DEPENDABLE, evidence);

        Assert.Throws<IllegalStateTransitionException>(() =>
            record.TransitionTo(UvVisibilityState.VISIBLE, evidence));
    }

    [Fact]
    public void Transition_With_Failed_Evidence_Throws_InsufficientEvidenceException()
    {
        var record = new UvVisibilityRecord
        {
            KoreId = "kore-004",
            TransactionId = "txn-004"
        };

        var failedEvidence = new PostingEvidence
        {
            TransactionId = "txn-004",
            KoreId = "kore-004",
            CorrelationId = "corr-004",
            Timestamp = DateTimeOffset.UtcNow,
            Items = new List<EvidenceItem>()
        };
        failedEvidence.Evaluate();

        Assert.Throws<InsufficientEvidenceException>(() =>
            record.TransitionTo(UvVisibilityState.VISIBLE, failedEvidence));
    }

    [Fact]
    public void Exception_State_Can_Be_Forced()
    {
        var record = new UvVisibilityRecord
        {
            KoreId = "kore-005",
            TransactionId = "txn-005"
        };

        var evidence = MakePostedEvidence("txn-005", "kore-005");
        record.TransitionTo(UvVisibilityState.VISIBLE, evidence);

        record.ForceException("Compliance hold triggered");

        Assert.Equal(UvVisibilityState.EXCEPTION, record.CurrentState);
    }

    [Fact]
    public void Exception_Can_Recover_To_Not_Visible()
    {
        var record = new UvVisibilityRecord
        {
            KoreId = "kore-006",
            TransactionId = "txn-006"
        };

        var evidence = MakePostedEvidence("txn-006", "kore-006");
        record.TransitionTo(UvVisibilityState.VISIBLE, evidence);
        record.ForceException("AML hold");

        record.TransitionTo(UvVisibilityState.NOT_VISIBLE, evidence);
        Assert.Equal(UvVisibilityState.NOT_VISIBLE, record.CurrentState);
    }

    private static PostingEvidence MakePostedEvidence(string txnId, string koreId)
    {
        var evidence = new PostingEvidence
        {
            TransactionId = txnId,
            KoreId = koreId,
            CorrelationId = $"corr-{koreId}",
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
                    Hash = "sha256:valid"
                }
            }
        };
        evidence.Evaluate();
        return evidence;
    }
}
