using System.Security.Cryptography;
using System.Text;
using KoreAudit.Core.Models;
using Microsoft.Extensions.Logging;

namespace KoreAudit.Core.Services;

public sealed class HashChainService
{
    private readonly ILogger<HashChainService> _logger;

    public HashChainService(ILogger<HashChainService> logger) => _logger = logger;

    public string ComputeEntryHash(string payloadHash, string previousHash, long sequenceNumber, string streamId)
    {
        var input = $"{streamId}|{sequenceNumber}|{previousHash}|{payloadHash}";
        var hash = SHA256.HashData(Encoding.UTF8.GetBytes(input));
        return Convert.ToHexStringLower(hash);
    }

    public string ComputeMerkleRoot(IReadOnlyList<string> hashes)
    {
        if (hashes.Count == 0) return string.Empty;
        if (hashes.Count == 1) return hashes[0];

        var layer = hashes.ToList();
        while (layer.Count > 1)
        {
            var next = new List<string>();
            for (var i = 0; i < layer.Count; i += 2)
            {
                var left = layer[i];
                var right = i + 1 < layer.Count ? layer[i + 1] : left;
                var combined = SHA256.HashData(Encoding.UTF8.GetBytes(left + right));
                next.Add(Convert.ToHexStringLower(combined));
            }
            layer = next;
        }
        return layer[0];
    }

    public bool VerifyChain(IReadOnlyList<AuditEntry> entries)
    {
        if (entries.Count == 0) return true;

        // Verify genesis entry
        var genesisExpected = ComputeEntryHash(entries[0].PayloadHash, "genesis",
            entries[0].SequenceNumber, entries[0].StreamId);
        if (genesisExpected != entries[0].EntryHash)
        {
            _logger.LogCritical("Hash chain genesis entry tampered in stream {Stream}", entries[0].StreamId);
            return false;
        }

        for (var i = 1; i < entries.Count; i++)
        {
            var expected = ComputeEntryHash(entries[i].PayloadHash, entries[i - 1].EntryHash,
                entries[i].SequenceNumber, entries[i].StreamId);
            if (expected != entries[i].EntryHash)
            {
                _logger.LogCritical("Hash chain broken at seq {Seq} in stream {Stream}", entries[i].SequenceNumber, entries[i].StreamId);
                return false;
            }
        }
        return true;
    }
}
