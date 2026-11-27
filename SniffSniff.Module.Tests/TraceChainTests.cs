using SniffSniff.Module.Services;
using Xunit;

namespace SniffSniff.Module.Tests;

public class TraceChainTests
{
    private static readonly DateTime At = new(2026, 11, 19, 0, 0, 0, DateTimeKind.Utc);

    private static string Hash(long seq = 1, string prev = TraceChain.GenesisHash, string type = "TRACE", string id = "a",
        string trace = "a", string action = "CREATE", string payload = "p") =>
        TraceChain.ComputeRecordHash(seq, prev, type, id, trace, action, TraceChain.Sha256Hex(payload), At);

    [Fact]
    public void Record_hash_is_deterministic()
    {
        Assert.Equal(Hash(), Hash());
        Assert.Matches("^[0-9a-f]{64}$", Hash());
    }

    [Fact]
    public void Record_hash_commits_to_every_field()
    {
        var baseline = Hash();
        Assert.NotEqual(baseline, Hash(seq: 2));
        Assert.NotEqual(baseline, Hash(prev: new string('1', 64)));
        Assert.NotEqual(baseline, Hash(type: "SPAN"));
        Assert.NotEqual(baseline, Hash(id: "b"));
        Assert.NotEqual(baseline, Hash(trace: "b"));
        Assert.NotEqual(baseline, Hash(action: "END"));
        Assert.NotEqual(baseline, Hash(payload: "q"));
        Assert.NotEqual(baseline, TraceChain.ComputeRecordHash(1, TraceChain.GenesisHash, "TRACE", "a", "a", "CREATE",
            TraceChain.Sha256Hex("p"), At.AddTicks(1)));
    }
}
