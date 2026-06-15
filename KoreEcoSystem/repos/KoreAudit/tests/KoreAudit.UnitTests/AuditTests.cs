using Xunit;
using KoreAudit.Core.Services;
using KoreAudit.Infrastructure;
using Microsoft.Extensions.Logging.Abstractions;

namespace KoreAudit.UnitTests;

public class AuditTests
{
    private readonly InMemoryAuditStore _store;
    private readonly HashChainService _hashChain;

    public AuditTests()
    {
        _hashChain = new HashChainService(NullLogger<HashChainService>.Instance);
        _store = new InMemoryAuditStore(_hashChain);
    }

    [Fact]
    public async Task Append_CreatesEntry()
    {
        var entry = await _store.AppendAsync("stream1", "TestEvent", "{}", "hash", "sig", "key1", null);
        Assert.NotNull(entry);
        Assert.Equal(0, entry.SequenceNumber);
        Assert.NotEmpty(entry.EntryHash);
    }

    [Fact]
    public async Task Append_BuildsHashChain()
    {
        var e1 = await _store.AppendAsync("stream1", "Event1", "{}", "h1", "sig1", "k1", null);
        var e2 = await _store.AppendAsync("stream1", "Event2", "{}", "h2", "sig2", "k1", null);
        Assert.Equal(0, e1.SequenceNumber);
        Assert.Equal(1, e2.SequenceNumber);
        Assert.Equal(e1.EntryHash, e2.PreviousHash);
    }

    [Fact]
    public async Task GetEntry_ReturnsCorrectEntry()
    {
        var entry = await _store.AppendAsync("stream1", "Test", "{}", "h", "s", "k", null);
        var found = await _store.GetEntryAsync(entry.EventId);
        Assert.NotNull(found);
        Assert.Equal(entry.EventId, found.EventId);
    }

    [Fact]
    public void HashChain_VerifiesValidChain()
    {
        Assert.True(_hashChain.VerifyChain(new List<KoreAudit.Core.Models.AuditEntry>()));
    }

    [Fact]
    public void MerkleRoot_SingleHash()
    {
        var root = _hashChain.ComputeMerkleRoot(new[] { "abc123" });
        Assert.Equal("abc123", root);
    }

    [Fact]
    public void MerkleRoot_MultipleHashes_Deterministic()
    {
        var hashes = new[] { "a", "b", "c", "d" };
        var r1 = _hashChain.ComputeMerkleRoot(hashes);
        var r2 = _hashChain.ComputeMerkleRoot(hashes);
        Assert.Equal(r1, r2);
    }
}
