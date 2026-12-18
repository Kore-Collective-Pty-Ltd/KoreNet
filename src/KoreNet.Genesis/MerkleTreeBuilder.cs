using System.Security.Cryptography;
using System.Text;

namespace KoreNet.Genesis;

/// <summary>
/// Merkle Tree Builder for Genesis Anchoring.
/// Provides cryptographic proof of data integrity through Merkle root computation.
/// Version: 7.7.7 - Phase 1 Genesis Anchoring
/// </summary>
public class MerkleTreeBuilder
{
    private readonly List<MerkleNode> _leaves = new();
    private MerkleNode? _root;

    /// <summary>
    /// Adds a leaf node to the Merkle tree from raw data.
    /// </summary>
    public void AddLeaf(string data, string dataType, string dataId)
    {
        var hash = ComputeSha256Hash(data);
        _leaves.Add(new MerkleNode
        {
            Hash = hash,
            Level = 0,
            Index = _leaves.Count,
            DataType = dataType,
            DataId = dataId,
            OriginalData = data
        });
    }

    /// <summary>
    /// Adds a leaf node with a pre-computed hash.
    /// </summary>
    public void AddLeafHash(string hash, string dataType, string dataId)
    {
        _leaves.Add(new MerkleNode
        {
            Hash = hash,
            Level = 0,
            Index = _leaves.Count,
            DataType = dataType,
            DataId = dataId
        });
    }

    /// <summary>
    /// Builds the Merkle tree and returns the structure.
    /// </summary>
    public MerkleTreeStructure Build()
    {
        if (_leaves.Count == 0)
        {
            var emptyRoot = ComputeSha256Hash("EMPTY_MERKLE_TREE");
            return new MerkleTreeStructure
            {
                Root = emptyRoot,
                Depth = 0,
                LeafCount = 0,
                Nodes = new List<MerkleNode>()
            };
        }

        var allNodes = new List<MerkleNode>(_leaves);
        var currentLevel = _leaves.Select(l => l.Hash).ToList();
        var level = 0;

        while (currentLevel.Count > 1)
        {
            var nextLevel = new List<string>();
            level++;

            for (int i = 0; i < currentLevel.Count; i += 2)
            {
                string left = currentLevel[i];
                string right = (i + 1 < currentLevel.Count) ? currentLevel[i + 1] : currentLevel[i];
                
                var combined = left + right;
                var parentHash = ComputeSha256Hash(combined);
                
                var parentNode = new MerkleNode
                {
                    Hash = parentHash,
                    Level = level,
                    Index = nextLevel.Count,
                    LeftChildHash = left,
                    RightChildHash = right
                };
                
                allNodes.Add(parentNode);
                nextLevel.Add(parentHash);
            }

            currentLevel = nextLevel;
        }

        _root = allNodes.LastOrDefault();

        return new MerkleTreeStructure
        {
            Root = currentLevel.FirstOrDefault() ?? ComputeSha256Hash("EMPTY_MERKLE_TREE"),
            Depth = level + 1,
            LeafCount = _leaves.Count,
            Nodes = allNodes
        };
    }

    /// <summary>
    /// Computes the Merkle root from a list of leaf hashes.
    /// </summary>
    public static string ComputeMerkleRoot(List<string> leafHashes)
    {
        if (leafHashes.Count == 0)
        {
            return ComputeSha256Hash("EMPTY_MERKLE_TREE");
        }

        if (leafHashes.Count == 1)
        {
            return leafHashes[0];
        }

        var currentLevel = new List<string>(leafHashes);

        while (currentLevel.Count > 1)
        {
            var nextLevel = new List<string>();

            for (int i = 0; i < currentLevel.Count; i += 2)
            {
                string left = currentLevel[i];
                string right = (i + 1 < currentLevel.Count) ? currentLevel[i + 1] : currentLevel[i];
                
                var combined = left + right;
                nextLevel.Add(ComputeSha256Hash(combined));
            }

            currentLevel = nextLevel;
        }

        return currentLevel[0];
    }

    /// <summary>
    /// Generates a Merkle proof for a specific leaf.
    /// </summary>
    public MerkleProof? GenerateProof(int leafIndex)
    {
        if (leafIndex < 0 || leafIndex >= _leaves.Count)
            return null;

        var proof = new MerkleProof
        {
            LeafIndex = leafIndex,
            LeafHash = _leaves[leafIndex].Hash,
            Siblings = new List<MerkleProofSibling>()
        };

        var currentLevel = _leaves.Select(l => l.Hash).ToList();
        var currentIndex = leafIndex;

        while (currentLevel.Count > 1)
        {
            var siblingIndex = (currentIndex % 2 == 0) ? currentIndex + 1 : currentIndex - 1;
            
            if (siblingIndex < currentLevel.Count)
            {
                proof.Siblings.Add(new MerkleProofSibling
                {
                    Hash = currentLevel[siblingIndex],
                    IsLeft = currentIndex % 2 != 0
                });
            }
            else
            {
                proof.Siblings.Add(new MerkleProofSibling
                {
                    Hash = currentLevel[currentIndex],
                    IsLeft = false
                });
            }

            var nextLevel = new List<string>();
            for (int i = 0; i < currentLevel.Count; i += 2)
            {
                string left = currentLevel[i];
                string right = (i + 1 < currentLevel.Count) ? currentLevel[i + 1] : currentLevel[i];
                nextLevel.Add(ComputeSha256Hash(left + right));
            }

            currentLevel = nextLevel;
            currentIndex /= 2;
        }

        proof.Root = currentLevel.FirstOrDefault() ?? string.Empty;
        return proof;
    }

    /// <summary>
    /// Verifies a Merkle proof.
    /// </summary>
    public static bool VerifyProof(MerkleProof proof)
    {
        if (proof is null || proof.LeafIndex < 0 || !IsSha256Hash(proof.LeafHash) ||
            !IsSha256Hash(proof.Root) || proof.Siblings is null || proof.Siblings.Count > 31)
            return false;

        var currentHash = proof.LeafHash;
        var currentIndex = proof.LeafIndex;

        foreach (var sibling in proof.Siblings)
        {
            if (sibling is null || !IsSha256Hash(sibling.Hash) || sibling.IsLeft != (currentIndex % 2 != 0))
                return false;
            currentHash = sibling.IsLeft
                ? ComputeSha256Hash(sibling.Hash + currentHash)
                : ComputeSha256Hash(currentHash + sibling.Hash);
            currentIndex /= 2;
        }

        return currentIndex == 0 && string.Equals(currentHash, proof.Root, StringComparison.Ordinal);
    }

    public static bool VerifyProof(MerkleProof proof, string expectedRoot) =>
        IsSha256Hash(expectedRoot) && proof is not null &&
        string.Equals(proof.Root, expectedRoot, StringComparison.Ordinal) && VerifyProof(proof);

    private static bool IsSha256Hash(string? hash) =>
        hash is { Length: 64 } && hash.All(character =>
            character is >= '0' and <= '9' or >= 'a' and <= 'f' or >= 'A' and <= 'F');

    /// <summary>
    /// Resets the builder for reuse.
    /// </summary>
    public void Clear()
    {
        _leaves.Clear();
        _root = null;
    }

    private static string ComputeSha256Hash(string input)
    {
        var bytes = Encoding.UTF8.GetBytes(input);
        var hash = SHA256.HashData(bytes);
        return Convert.ToHexString(hash).ToLowerInvariant();
    }
}

/// <summary>
/// Represents a node in the Merkle tree.
/// </summary>
public class MerkleNode
{
    public string Hash { get; set; } = string.Empty;
    public int Level { get; set; }
    public int Index { get; set; }
    public string? LeftChildHash { get; set; }
    public string? RightChildHash { get; set; }
    public string? DataType { get; set; }
    public string? DataId { get; set; }
    public string? OriginalData { get; set; }
}

/// <summary>
/// Represents the complete Merkle tree structure.
/// </summary>
public class MerkleTreeStructure
{
    public string Root { get; set; } = string.Empty;
    public int Depth { get; set; }
    public int LeafCount { get; set; }
    public List<MerkleNode> Nodes { get; set; } = new();
}

/// <summary>
/// Represents a Merkle proof for a specific leaf.
/// </summary>
public class MerkleProof
{
    public int LeafIndex { get; set; }
    public string LeafHash { get; set; } = string.Empty;
    public string Root { get; set; } = string.Empty;
    public List<MerkleProofSibling> Siblings { get; set; } = new();
}

/// <summary>
/// Represents a sibling node in a Merkle proof.
/// </summary>
public class MerkleProofSibling
{
    public string Hash { get; set; } = string.Empty;
    public bool IsLeft { get; set; }
}
