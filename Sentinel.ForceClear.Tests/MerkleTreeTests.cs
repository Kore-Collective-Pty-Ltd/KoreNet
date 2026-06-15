using FluentAssertions;
using Sentinel.ForceClear.Domain.Models;
using Xunit;

namespace Sentinel.ForceClear.Tests;

/// <summary>
/// Unit tests for merkle tree determinism
/// </summary>
public class MerkleTreeTests
{
    [Fact]
    public void BuildMerkleRoot_ReturnsDeterministicRoot()
    {
        // Arrange
        var hashes = new List<string>
        {
            "hash1",
            "hash2",
            "hash3",
            "hash4"
        };

        // Act
        var root1 = MerkleTreeBuilder.BuildMerkleRoot(hashes);
        var root2 = MerkleTreeBuilder.BuildMerkleRoot(hashes);

        // Assert
        root1.Should().Be(root2);
    }

    [Fact]
    public void BuildMerkleRoot_SingleHash_ReturnsSameHash()
    {
        // Arrange
        var hashes = new List<string> { "single-hash" };

        // Act
        var root = MerkleTreeBuilder.BuildMerkleRoot(hashes);

        // Assert
        root.Should().Be("single-hash");
    }

    [Fact]
    public void BuildMerkleRoot_EmptyList_ReturnsEmptyString()
    {
        // Arrange
        var hashes = new List<string>();

        // Act
        var root = MerkleTreeBuilder.BuildMerkleRoot(hashes);

        // Assert
        root.Should().BeEmpty();
    }

    [Fact]
    public void BuildMerkleRoot_TwoHashes_CombinesCorrectly()
    {
        // Arrange
        var hashes = new List<string> { "hash1", "hash2" };

        // Act
        var root = MerkleTreeBuilder.BuildMerkleRoot(hashes);

        // Assert
        root.Should().NotBeEmpty();
        root.Should().HaveLength(64); // SHA256 hex string
    }

    [Fact]
    public void BuildMerkleRoot_OddNumberOfHashes_HandlesCorrectly()
    {
        // Arrange
        var hashes = new List<string>
        {
            "hash1",
            "hash2",
            "hash3"
        };

        // Act
        var root = MerkleTreeBuilder.BuildMerkleRoot(hashes);

        // Assert
        root.Should().NotBeEmpty();
        root.Should().HaveLength(64);
    }

    [Fact]
    public void BuildMerkleRoot_DifferentInputs_ProduceDifferentRoots()
    {
        // Arrange
        var hashes1 = new List<string> { "hash1", "hash2" };
        var hashes2 = new List<string> { "hash1", "hash3" };

        // Act
        var root1 = MerkleTreeBuilder.BuildMerkleRoot(hashes1);
        var root2 = MerkleTreeBuilder.BuildMerkleRoot(hashes2);

        // Assert
        root1.Should().NotBe(root2);
    }

    [Fact]
    public void BuildMerkleRoot_OrderMatters()
    {
        // Arrange
        var hashes1 = new List<string> { "hash1", "hash2" };
        var hashes2 = new List<string> { "hash2", "hash1" };

        // Act
        var root1 = MerkleTreeBuilder.BuildMerkleRoot(hashes1);
        var root2 = MerkleTreeBuilder.BuildMerkleRoot(hashes2);

        // Assert
        root1.Should().NotBe(root2);
    }

    [Fact]
    public void BuildMerkleRoot_LargeNumberOfHashes_WorksCorrectly()
    {
        // Arrange
        var hashes = Enumerable.Range(1, 1000)
            .Select(i => $"hash-{i}")
            .ToList();

        // Act
        var root = MerkleTreeBuilder.BuildMerkleRoot(hashes);

        // Assert
        root.Should().NotBeEmpty();
        root.Should().HaveLength(64);
    }

    [Fact]
    public void BuildMerkleRoot_PowerOfTwoHashes_WorksCorrectly()
    {
        // Arrange
        var hashes = Enumerable.Range(1, 8)
            .Select(i => $"hash-{i}")
            .ToList();

        // Act
        var root = MerkleTreeBuilder.BuildMerkleRoot(hashes);

        // Assert
        root.Should().NotBeEmpty();
        root.Should().HaveLength(64);
    }
}
