using System.Text.Json;
using FluentAssertions;
using KoreNet.Monetary.V2.Evidence.Models;
using KoreNet.Monetary.V2.Evidence.Services;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreNet.Monetary.V2.Evidence.Tests;

public class EvidenceServiceTests
{
    private static EvidenceService MakeService()
    {
        var config = new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?>
        {
            ["Chains:0:key"] = "korechain",
            ["Chains:0:name"] = "KoreChain",
            ["Chains:0:chainId"] = "7777",
            ["Chains:0:rpcUrl"] = "https://rpc.korenet.cloud",
            ["Chains:0:role"] = "canonical",
            ["Chains:1:key"] = "ethereum",
            ["Chains:1:name"] = "Ethereum",
            ["Chains:1:chainId"] = "1",
            ["Chains:1:rpcUrl"] = "https://ethereum-rpc.publicnode.com",
            ["Chains:1:role"] = "bridged",
        }).Build();
        return new EvidenceService(config, new NoOpEventPublisher(NullLogger<NoOpEventPublisher>.Instance),
            NullLogger<EvidenceService>.Instance);
    }

    private static TokenEvidence Token(string key, string supplyUnits, int decimals = 6,
        string? circulatingUnits = null) => new()
    {
        Key = key, Address = "0x" + key, Symbol = key, Decimals = decimals,
        InScope = true, Deployed = true,
        TotalSupply = supplyUnits,
        TotalSupplyFormatted = supplyUnits,
        CirculatingSupply = circulatingUnits,
        CirculatingSupplyFormatted = circulatingUnits
    };

    private static ChainEvidence Chain(string key, string name, long chainId, params TokenEvidence[] tokens) => new()
    {
        ChainKey = key, ChainName = name, ConfiguredChainId = chainId,
        BlockNumber = 100, Status = EvidenceStatus.Reconciled,
        Tokens = tokens.ToList()
    };

    private static JsonElement Serialize(object value) =>
        JsonDocument.Parse(JsonSerializer.Serialize(value)).RootElement;

    [Fact]
    public void ResolveEnv_UsesFallback_WhenEnvMissing()
    {
        Environment.SetEnvironmentVariable("KORENET_TEST_MISSING_VAR", null);
        EvidenceService.ResolveEnv("${KORENET_TEST_MISSING_VAR:-https://default.example}")
            .Should().Be("https://default.example");
    }

    [Fact]
    public void ResolveEnv_UsesEnvValue_WhenSet()
    {
        Environment.SetEnvironmentVariable("KORENET_TEST_SET_VAR", "https://override.example");
        try
        {
            EvidenceService.ResolveEnv("${KORENET_TEST_SET_VAR:-https://default.example}")
                .Should().Be("https://override.example");
        }
        finally { Environment.SetEnvironmentVariable("KORENET_TEST_SET_VAR", null); }
    }

    [Fact]
    public void SupplyLedger_SeparatesCanonicalFromBridged()
    {
        var svc = MakeService();
        var snap = new[]
        {
            Chain("korechain", "KoreChain", 7777, Token("KUSDv2", "0")),
            Chain("ethereum", "Ethereum", 1, Token("KUSDv2", "10000000000000"))
        };

        var ledger = Serialize(svc.BuildSupplyLedger(snap));
        var row = ledger.GetProperty("ledger").EnumerateArray().Single(t => t.GetProperty("token").GetString() == "KUSDv2");

        row.GetProperty("globalCanonicalSupply").GetString().Should().Be("0");
        row.GetProperty("bridgedRepresentationSupply").GetString().Should().Be("10000000000000");
        row.GetProperty("byChain").GetArrayLength().Should().Be(2);
    }

    [Fact]
    public void SupplyLedger_ReportsCirculatingSeparateFromCanonical()
    {
        var svc = MakeService();
        var snap = new[]
        {
            Chain("korechain", "KoreChain", 7777, Token("KUSDv2", "99000100009600007", circulatingUnits: "5000000000000")),
            Chain("ethereum", "Ethereum", 1, Token("KUSDv2", "10060750000", circulatingUnits: "10060750000"))
        };

        var ledger = Serialize(svc.BuildSupplyLedger(snap));
        var row = ledger.GetProperty("ledger").EnumerateArray().Single(t => t.GetProperty("token").GetString() == "KUSDv2");

        row.GetProperty("globalCanonicalSupply").GetString().Should().Be("99000100009600007");
        row.GetProperty("globalCirculatingSupply").GetString().Should().Be("5000000000000");
        var byChain = row.GetProperty("byChain").EnumerateArray().ToList();
        byChain.Single(c => c.GetProperty("chain").GetString() == "korechain")
            .GetProperty("circulatingSupply").GetString().Should().Be("5000000000000");
    }

    [Fact]
    public void SupplyLedger_CirculatingIsNullWhenNotComputed()
    {
        var svc = MakeService();
        var snap = new[] { Chain("korechain", "KoreChain", 7777, Token("KUSDv2", "1000")) };

        var ledger = Serialize(svc.BuildSupplyLedger(snap));
        var row = ledger.GetProperty("ledger").EnumerateArray().Single();

        row.GetProperty("globalCirculatingSupply").ValueKind.Should().Be(JsonValueKind.Null);
    }

    [Fact]
    public void Reconciliation_ExposesCanonicalCirculatingUnits()
    {
        var svc = MakeService();
        var snap = new[]
        {
            Chain("korechain", "KoreChain", 7777, Token("KUSDv2", "99000100009600007", circulatingUnits: "5000000000000")),
            Chain("ethereum", "Ethereum", 1, Token("KUSDv2", "10060750000"))
        };

        var recon = Serialize(svc.BuildReconciliation(snap));
        var report = recon.GetProperty("tokenReports").EnumerateArray().Single(t => t.GetProperty("token").GetString() == "KUSDv2");

        report.GetProperty("canonicalCirculatingSupplyUnits").GetString().Should().Be("5000000000000");
        report.GetProperty("canonicalSupplyUnits").GetString().Should().Be("99000100009600007");
    }

    [Fact]
    public void Reconciliation_FlagsUnbackedBridgedSupply()
    {
        var svc = MakeService();
        var snap = new[]
        {
            Chain("korechain", "KoreChain", 7777, Token("KUSDv2", "0")),
            Chain("ethereum", "Ethereum", 1, Token("KUSDv2", "10000000000000"))
        };

        var recon = Serialize(svc.BuildReconciliation(snap));
        var report = recon.GetProperty("tokenReports").EnumerateArray().Single(t => t.GetProperty("token").GetString() == "KUSDv2");

        report.GetProperty("reconciliationStatus").GetString().Should().Be("REVIEW_REQUIRED_UNBACKED_BRIDGED_SUPPLY");
        report.GetProperty("unbackedBridgedSupply").GetBoolean().Should().BeTrue();
    }

    [Fact]
    public void Reconciliation_FlagsMirroredIdenticalSupply()
    {
        var svc = MakeService();
        var snap = new[]
        {
            Chain("korechain", "KoreChain", 7777, Token("KUSDv2", "5000000")),
            Chain("ethereum", "Ethereum", 1, Token("KUSDv2", "5000000"))
        };

        var recon = Serialize(svc.BuildReconciliation(snap));
        var report = recon.GetProperty("tokenReports").EnumerateArray().Single(t => t.GetProperty("token").GetString() == "KUSDv2");

        report.GetProperty("reconciliationStatus").GetString().Should().Be("REVIEW_REQUIRED_IDENTICAL_SUPPLY_ACROSS_CHAINS");
        report.GetProperty("mirroredIdenticalSupply").GetBoolean().Should().BeTrue();
    }

    [Fact]
    public void Reconciliation_PassesWhenBridgedSupplyIsLockedBacked()
    {
        var svc = MakeService();
        var kore = Chain("korechain", "KoreChain", 7777, Token("KUSDv2", "0"));
        kore.Bridges.Add(new BridgeEvidence
        {
            ChainKey = "korechain", BridgeAddress = "0xbridge", Deployed = true,
            LockedBalances = new Dictionary<string, string> { ["KUSDv2"] = "10000000000000" }
        });
        var snap = new[]
        {
            kore,
            Chain("ethereum", "Ethereum", 1, Token("KUSDv2", "10000000000000"))
        };

        var recon = Serialize(svc.BuildReconciliation(snap));
        var report = recon.GetProperty("tokenReports").EnumerateArray().Single(t => t.GetProperty("token").GetString() == "KUSDv2");

        report.GetProperty("bridgeLockedUnits").GetString().Should().Be("10000000000000");
        report.GetProperty("reconciliationStatus").GetString().Should().Be("RECORDED");
        report.GetProperty("unbackedBridgedSupply").GetBoolean().Should().BeFalse();
    }

    [Fact]
    public void Backing_UintMaxCoverageSentinelRendersAsNull()
    {
        var svc = MakeService();
        var chain = Chain("korechain", "KoreChain", 7777);
        chain.Monetary = new MonetaryEvidence
        {
            Address = "0xmonetary", Deployed = true, Paused = false,
            M0SovereignReserves = "0", M1Circulating = "0",
            ReserveCoverageBps = "115792089237316195423570985008687907853269984665640564039457584007913129639935", // type(uint256).max sentinel for zero circulating
            GenesisSeedComplete = "false"
        };

        var backing = Serialize(svc.BuildBacking(new[] { chain }));
        var row = backing.EnumerateArray().Single();

        row.GetProperty("backingRatio").ValueKind.Should().Be(JsonValueKind.Null);
        row.GetProperty("genesisSeedComplete").GetString().Should().Be("false");
    }

    [Fact]
    public void ParseReserveMap_ParsesTokenFieldPairs()
    {
        var map = EvidenceService.ParseReserveMap("VPT=vpt_reserve,AMTS=amts_reserve");
        map.Should().HaveCount(2);
        map[0].TokenKey.Should().Be("VPT");
        map[0].Field.Should().Be("vpt_reserve");
        map[1].TokenKey.Should().Be("AMTS");
        map[1].Field.Should().Be("amts_reserve");
    }

    [Fact]
    public void ParseReserveMap_HandlesEmptyAndMalformed()
    {
        EvidenceService.ParseReserveMap(null).Should().BeEmpty();
        EvidenceService.ParseReserveMap("").Should().BeEmpty();
        EvidenceService.ParseReserveMap("noequals,=nokey,K=").Should().BeEmpty();
    }

    [Fact]
    public void GetJsonString_ReadsNestedDotPath()
    {
        using var doc = JsonDocument.Parse("{\"pool_state\":{\"vpt_reserve\":\"10\"},\"other\":{\"deep\":{\"x\":\"42\"}}}");
        EvidenceService.GetJsonString(doc.RootElement, "pool_state.vpt_reserve").Should().Be("10");
        EvidenceService.GetJsonString(doc.RootElement, "other.deep.x").Should().Be("42");
        EvidenceService.GetJsonString(doc.RootElement, "missing.path").Should().BeNull();
    }

    [Fact]
    public void ParseQuery_ProducesSerializableNestedStructure()
    {
        var q = EvidenceService.ParseQuery("{\"pool_state\":{}}");
        q.Should().NotBeNull();
        q.Should().ContainKey("pool_state");
        JsonSerializer.Serialize(q).Should().Be("{\"pool_state\":{}}");
        EvidenceService.ParseQuery("not json").Should().BeNull();
    }

    [Fact]
    public void GetJsonTime_ReadsEpochAndIso()
    {
        using var doc = JsonDocument.Parse("{\"a\":1794891599,\"b\":\"2026-11-17T00:48:09Z\"}");
        EvidenceService.GetJsonTime(doc.RootElement, "a")
            .Should().Be(DateTimeOffset.FromUnixTimeSeconds(1794891599));
        EvidenceService.GetJsonTime(doc.RootElement, "b")
            .Should().Be(DateTimeOffset.Parse("2026-11-17T00:48:09Z"));
    }
}
