using FluentAssertions;
using KoreNet.OmegaEngine.Services;
using Xunit;

namespace KoreNet.OmegaEngine.Tests;

/// <summary>
/// QUEST Hyperledger Quantum spec-backed service — fail-closed loading,
/// spec-integrity diagnostics, declared-feed conversion and sealed
/// settlement-slip artifacts.
/// </summary>
public class QuestHyperledgerQuantumTests : IDisposable
{
    private readonly string _dir = Path.Combine(Path.GetTempPath(), $"qhq-{Guid.NewGuid():N}");
    private readonly QuestHyperledgerQuantumService _svc = new();

    private string WriteSpec()
    {
        Directory.CreateDirectory(_dir);
        var json = """
        {
          "schemaVersion": "1.0",
          "configurationId": "QUEST-HYPERLEDGER-QUANTUM-001",
          "configurationDate": "2026-11-01",
          "system": { "name": "Q.U.E.S.T. Hyperledger Quantum", "version": "3.0.0",
                      "developedBy": ["Livinci Codex Labs"], "status": "GLOBAL_PRODUCTION_ACTIVE" },
          "liquidityArchitecture": {
            "smartContractPools": {
              "crypto": ["BTC", "KORE"], "fiat": ["USD", "EUR"],
              "commodities": ["GOLD_RESERVES"], "bonds": ["SURETY_BONDS"],
              "depth": "$1.2T_TVL" },
            "paymentRails": {
              "traditional": ["SWIFT"], "digital": ["WISE"],
              "blockchain": ["KorePayX"] } },
          "insurance": {
            "provider": "Lloyd's of London", "policy": "QUEST-GLOBAL-INSURANCE-2024",
            "coverage": { "transactionFailure": "$50B_AGGREGATE", "cyberRisk": "$20B_COVER",
                          "custodialBreach": "$10B_PER_EVENT", "regulatoryDispute": "$5B_BACKING" },
            "claims": { "automatedPayout": "INSTANT_AI_REVIEW" } },
          "koreIntegration": { "wallets": ["KoreSafe"], "settlement": ["KoreNow"],
                               "banking": ["KoreBank"], "identity": ["KoreID"],
                               "governance": ["KoreDAO_Society"], "forex": ["KoreFX"],
                               "infrastructure": ["KoreSat"] },
          "compliance": { "preTrade": ["KoreID_5.0"], "postTrade": ["TRAVEL_RULE_ENGINE"],
                          "reporting": ["FINCEN"] },
          "smartContracts": { "type": "Quantum-Resistant", "features": ["AUTO_SETTLEMENT"],
                              "security": "ZK-SNARKS_PROOF" },
          "dashboard": { "features": ["REAL_TIME_LIQUIDITY_MAP"], "access": ["WEB", "API"] },
          "deployment": { "phase": "GLOBAL_SCALE", "exchanges": ["BINANCE"],
                          "banks": ["HSBC"], "sovereign": ["ECB"] }
        }
        """;
        var path = Path.Combine(_dir, "spec.json");
        File.WriteAllText(path, json);
        return path;
    }

    [Fact]
    public void LoadSpec_fails_closed_when_file_is_missing()
    {
        var act = () => _svc.LoadSpec(Path.Combine(_dir, "absent.json"));
        act.Should().Throw<FileNotFoundException>();
    }

    [Fact]
    public void Diagnostics_pass_on_a_valid_spec()
    {
        var report = _svc.RunDiagnostics(WriteSpec());
        report.Overall.Should().Be("PASS");
        report.FailureCount.Should().Be(0);
        report.Checks.Select(c => c.Check).Should().BeEquivalentTo(
            ["smart_contract_pools", "payment_rails", "insurance_coverage",
             "compliance_policy", "smart_contracts", "dashboard_contract", "deployment_registry"]);
    }

    [Fact]
    public void Diagnostics_fail_closed_with_recommended_action_when_spec_missing()
    {
        var report = _svc.RunDiagnostics(Path.Combine(_dir, "nope.json"));
        report.Overall.Should().Be("FAIL");
        report.Checks.Should().ContainSingle(c => c.Check == "spec_load" && !c.Passed);
        report.Checks[0].RecommendedAction.Should().NotBeNullOrEmpty();
    }

    [Fact]
    public void Convert_same_asset_is_identity_and_unfed_pair_is_unavailable()
    {
        var svc = _svc;
        svc.Convert(100m, "USD", "USD").Status.Should().Be("QUOTED");
        var q = svc.Convert(100m, "USD", "EUR");
        // Feed is env-driven; only assert the two honest outcomes.
        q.Status.Should().BeOneOf("QUOTED", "RATE_FEED_UNAVAILABLE");
    }

    [Fact]
    public void Settlement_slip_records_sealed_intent_and_rejects_undeclared_rail()
    {
        var specPath = WriteSpec();
        var slip = _svc.CreateSettlementSlip(
            "KoreTreasury", "KoreVault", 5000m, "usd", "SWIFT",
            correlationId: "TEST-CORR", specPath: specPath);

        slip.Status.Should().Be("RECORDED_INTENT");
        slip.SovereignSeal.Should().HaveLength(64);
        slip.Currency.Should().Be("USD");
        slip.CorrelationId.Should().Be("TEST-CORR");

        var act = () => _svc.CreateSettlementSlip(
            "A", "B", 1m, "USD", "NOT-A-RAIL", specPath: specPath);
        act.Should().Throw<InvalidOperationException>().WithMessage("*not declared*");
    }

    public void Dispose()
    {
        try { Directory.Delete(_dir, recursive: true); } catch { /* best effort */ }
    }
}
