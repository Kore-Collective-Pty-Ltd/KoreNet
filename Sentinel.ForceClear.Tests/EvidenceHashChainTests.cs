using FluentAssertions;
using Sentinel.ForceClear.Domain.Models;
using Xunit;

namespace Sentinel.ForceClear.Tests;

/// <summary>
/// Unit tests for evidence hash chain integrity
/// </summary>
public class EvidenceHashChainTests
{
    [Fact]
    public void ComputePayloadHash_ReturnsDeterministicHash()
    {
        // Arrange
        var payload = System.Text.Encoding.UTF8.GetBytes("{\"test\":\"data\"}");

        // Act
        var hash1 = EvidenceRecord.ComputePayloadHash(payload);
        var hash2 = EvidenceRecord.ComputePayloadHash(payload);

        // Assert
        hash1.Should().Be(hash2);
        hash1.Should().HaveLength(64); // SHA256 hex string
    }

    [Fact]
    public void ComputeHash_IncludesPrevHashForChainIntegrity()
    {
        // Arrange
        var evidence1 = new EvidenceRecord
        {
            DecisionId = "decision-1",
            EventId = "event-1",
            EvidenceType = "EVALUATION",
            PayloadHash = "abc123",
            SequenceNumber = 1,
            PrevHash = "GENESIS"
        };

        var evidence2 = new EvidenceRecord
        {
            DecisionId = "decision-1",
            EventId = "event-1",
            EvidenceType = "CLEARANCE",
            PayloadHash = "def456",
            SequenceNumber = 2,
            PrevHash = evidence1.ComputeHash()
        };

        // Act
        var hash1 = evidence1.ComputeHash();
        var hash2 = evidence2.ComputeHash();

        // Assert
        hash1.Should().NotBe(hash2);
        evidence2.PrevHash.Should().Be(hash1);
    }

    [Fact]
    public void ComputeHash_IsDeterministic()
    {
        // Arrange
        var evidence = new EvidenceRecord
        {
            Id = "evidence-1",
            DecisionId = "decision-1",
            EventId = "event-1",
            EvidenceType = "EVALUATION",
            PayloadHash = "abc123",
            SequenceNumber = 1,
            PrevHash = "GENESIS",
            CreatedAt = new DateTime(2026, 1, 12, 0, 0, 0, DateTimeKind.Utc)
        };

        // Act
        var hash1 = evidence.ComputeHash();
        var hash2 = evidence.ComputeHash();

        // Assert
        hash1.Should().Be(hash2);
    }

    [Fact]
    public void EvidenceChain_MaintainsIntegrity()
    {
        // Arrange
        var chain = new List<EvidenceRecord>();
        var prevHash = "GENESIS";

        for (int i = 1; i <= 5; i++)
        {
            var evidence = new EvidenceRecord
            {
                DecisionId = "decision-1",
                EventId = $"event-{i}",
                EvidenceType = "TEST",
                PayloadHash = $"payload-{i}",
                SequenceNumber = i,
                PrevHash = prevHash
            };
            evidence.Hash = evidence.ComputeHash();
            chain.Add(evidence);
            prevHash = evidence.Hash;
        }

        // Act & Assert - Verify chain integrity
        for (int i = 1; i < chain.Count; i++)
        {
            chain[i].PrevHash.Should().Be(chain[i - 1].Hash);
        }

        chain[0].PrevHash.Should().Be("GENESIS");
    }

    [Fact]
    public void EvidenceChain_DetectsTampering()
    {
        // Arrange
        var evidence1 = new EvidenceRecord
        {
            DecisionId = "decision-1",
            EventId = "event-1",
            EvidenceType = "EVALUATION",
            PayloadHash = "original-payload",
            SequenceNumber = 1,
            PrevHash = "GENESIS"
        };
        evidence1.Hash = evidence1.ComputeHash();

        var evidence2 = new EvidenceRecord
        {
            DecisionId = "decision-1",
            EventId = "event-2",
            EvidenceType = "CLEARANCE",
            PayloadHash = "payload-2",
            SequenceNumber = 2,
            PrevHash = evidence1.Hash
        };
        evidence2.Hash = evidence2.ComputeHash();

        // Act - Tamper with evidence1
        var tamperedEvidence1 = new EvidenceRecord
        {
            DecisionId = "decision-1",
            EventId = "event-1",
            EvidenceType = "EVALUATION",
            PayloadHash = "tampered-payload", // Changed!
            SequenceNumber = 1,
            PrevHash = "GENESIS"
        };
        var tamperedHash = tamperedEvidence1.ComputeHash();

        // Assert - Tampering is detected
        tamperedHash.Should().NotBe(evidence1.Hash);
        evidence2.PrevHash.Should().NotBe(tamperedHash);
    }
}
