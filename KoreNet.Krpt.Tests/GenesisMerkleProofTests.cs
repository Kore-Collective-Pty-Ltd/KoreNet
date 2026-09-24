using System.Security.Cryptography;
using System.Text;
using KoreNet.Genesis;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class GenesisMerkleProofTests
{
    private static string Hash(string value) => Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(value))).ToLowerInvariant();

    [Fact]
    public void Empty_null_and_missing_fields_never_verify()
    {
        Assert.False(MerkleTreeBuilder.VerifyProof(new MerkleProof()));
        Assert.False(MerkleTreeBuilder.VerifyProof(null!));
        var leaf = Hash("fixture");
        Assert.False(MerkleTreeBuilder.VerifyProof(new MerkleProof { LeafHash = leaf, Root = leaf, Siblings = null! }));
        Assert.False(MerkleTreeBuilder.VerifyProof(new MerkleProof { LeafHash = leaf, Root = leaf, LeafIndex = -1 }));
        Assert.False(MerkleTreeBuilder.VerifyProof(new MerkleProof { LeafHash = leaf, Root = leaf, LeafIndex = 1 }));
    }

    [Theory]
    [InlineData(1)]
    [InlineData(2)]
    [InlineData(3)]
    [InlineData(5)]
    [InlineData(8)]
    [InlineData(17)]
    public void All_generated_proofs_verify_including_odd_and_singleton_trees(int count)
    {
        var builder = new MerkleTreeBuilder();
        for (var index = 0; index < count; index++) builder.AddLeaf($"fixture-{index}", "test", index.ToString());
        var tree = builder.Build();
        for (var index = 0; index < count; index++)
        {
            var proof = Assert.IsType<MerkleProof>(builder.GenerateProof(index));
            Assert.True(MerkleTreeBuilder.VerifyProof(proof));
            Assert.True(MerkleTreeBuilder.VerifyProof(proof, tree.Root));
        }
    }

    [Fact]
    public void Independent_two_leaf_vector_preserves_text_hashing_convention()
    {
        var left = Hash("left");
        var right = Hash("right");
        var root = Hash(left + right);
        var proof = new MerkleProof { LeafIndex = 1, LeafHash = right, Root = root,
            Siblings = [new MerkleProofSibling { Hash = left, IsLeft = true }] };
        Assert.True(MerkleTreeBuilder.VerifyProof(proof, root));
        proof.LeafIndex = 0;
        Assert.False(MerkleTreeBuilder.VerifyProof(proof, root));
        proof.LeafIndex = 1;
        proof.Siblings[0].IsLeft = false;
        Assert.False(MerkleTreeBuilder.VerifyProof(proof, root));
    }

    [Theory]
    [InlineData("")]
    [InlineData("abc")]
    [InlineData("gggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggg")]
    public void Equal_malformed_leaf_and_root_are_not_singleton_proofs(string malformed)
    {
        Assert.False(MerkleTreeBuilder.VerifyProof(new MerkleProof { LeafHash = malformed, Root = malformed }));
    }

    [Fact]
    public void Supplied_expected_root_rejects_self_consistent_forgery()
    {
        var proof = new MerkleProof { LeafHash = Hash("forged"), Root = Hash("forged") };
        Assert.True(MerkleTreeBuilder.VerifyProof(proof));
        Assert.False(MerkleTreeBuilder.VerifyProof(proof, Hash("approved")));
        Assert.False(MerkleTreeBuilder.VerifyProof(proof, ""));
        Assert.False(MerkleTreeBuilder.VerifyProof(proof, null!));
    }

    [Fact]
    public void Extra_sibling_refuses_against_independently_supplied_root()
    {
        var left = Hash("left");
        var right = Hash("right");
        var expectedRoot = Hash(left + right);
        var proof = new MerkleProof { LeafIndex = 0, LeafHash = left, Root = expectedRoot,
            Siblings = [new MerkleProofSibling { Hash = right, IsLeft = false }] };
        Assert.True(MerkleTreeBuilder.VerifyProof(proof, expectedRoot));

        var extraSibling = Hash("extra-sibling");
        proof.Siblings.Add(new MerkleProofSibling { Hash = extraSibling, IsLeft = false });
        Assert.False(MerkleTreeBuilder.VerifyProof(proof, expectedRoot));

        proof.Root = Hash(expectedRoot + extraSibling);
        Assert.True(MerkleTreeBuilder.VerifyProof(proof));
        Assert.False(MerkleTreeBuilder.VerifyProof(proof, expectedRoot));
    }

    [Fact]
    public void Tampered_hashes_null_siblings_and_out_of_path_indices_fail()
    {
        var builder = new MerkleTreeBuilder();
        builder.AddLeaf("first", "test", "first");
        builder.AddLeaf("second", "test", "second");
        var proof = builder.GenerateProof(0)!;
        proof.LeafIndex = 2;
        Assert.False(MerkleTreeBuilder.VerifyProof(proof));
        proof.LeafIndex = 0;
        proof.Siblings[0].Hash = Hash("tampered");
        Assert.False(MerkleTreeBuilder.VerifyProof(proof));
        proof.Siblings[0] = null!;
        Assert.False(MerkleTreeBuilder.VerifyProof(proof));
        proof.Siblings = Enumerable.Range(0, 32).Select(_ => new MerkleProofSibling { Hash = Hash("sibling") }).ToList();
        Assert.False(MerkleTreeBuilder.VerifyProof(proof));
    }
}