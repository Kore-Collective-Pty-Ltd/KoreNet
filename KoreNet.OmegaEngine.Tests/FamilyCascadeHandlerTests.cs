using System.Text.Json;
using KoreNet.OmegaEngine.Cascades;
using KoreNet.OmegaEngine.Harmonic;
using Xunit;

namespace KoreNet.OmegaEngine.Tests;

public sealed class FamilyCascadeHandlerTests
{
    private sealed class InlineResolver : ICascadePayloadResolver
    {
        private readonly JsonElement? _payload;
        public InlineResolver(string? json)
        {
            _payload = json is null ? null : JsonDocument.Parse(json).RootElement.Clone();
        }
        public Task<JsonElement?> ResolveAsync(string payloadRef, CancellationToken ct) =>
            Task.FromResult(_payload);
    }

    private static FamilyCascadeHandlers Handler(string? json) =>
        new(new InlineResolver(json), new DomainCascadeHandler(new HarmonicSealService()));

    private static CascadeEvent Evt(CascadeFamily family) =>
        new("ev-1", null, "corr-1", family, "payload-1",
            new[] { "identity:doc-1", "reconciliation:rec-1", "operator-execution:op-1",
                    "ledger-posting:lp-1", "verification:v-1", "harmonic-seal:hs-1" },
            DateTimeOffset.UtcNow);

    private static CascadeStage Stage(string id) => new(id, id, 0, Array.Empty<string>());

    [Fact]
    public async Task Unresolvable_payload_fails_closed()
    {
        var h = Handler(null);
        var r = await h.ExecuteAsync(Stage("classify_holdings"), Evt(CascadeFamily.Liquidity), default);
        Assert.False(r.Success);
        Assert.Contains("fail closed", r.Detail);
    }

    [Fact]
    public async Task Liquidity_custody_verified_via_mesh_invariants()
    {
        var json = """{"holdings":[{"kind":"ownership","assetId":"A","owner":"o1","custodian":"c1","quantity":1000,"currency":"ZAR"},{"kind":"custody","assetId":"A","owner":"o1","custodian":"c1","quantity":1000,"currency":"ZAR"},{"kind":"encumbrance","assetId":"A","owner":"o1","custodian":"c1","quantity":300,"currency":"ZAR","encumbranceRef":"l1"}]}""";
        var h = Handler(json);
        Assert.True((await h.ExecuteAsync(Stage("verify_custody"), Evt(CascadeFamily.Liquidity), default)).Success);
        var avail = await h.ExecuteAsync(Stage("compute_available"), Evt(CascadeFamily.Liquidity), default);
        Assert.True(avail.Success, avail.Detail);
        Assert.Contains("700", avail.Detail);
    }

    [Fact]
    public async Task Over_encumbered_custody_fails()
    {
        var json = """{"holdings":[{"kind":"ownership","assetId":"A","owner":"o1","custodian":"c1","quantity":100,"currency":"ZAR"},{"kind":"custody","assetId":"A","owner":"o1","custodian":"c1","quantity":100,"currency":"ZAR"},{"kind":"encumbrance","assetId":"A","owner":"o1","custodian":"c1","quantity":500,"currency":"ZAR","encumbranceRef":"l1"}]}""";
        var h = Handler(json);
        var r = await h.ExecuteAsync(Stage("verify_custody"), Evt(CascadeFamily.Liquidity), default);
        Assert.False(r.Success);
    }

    [Fact]
    public async Task Collateral_haircut_adjusted_coverage()
    {
        var json = """{"requiredCoverage":100,"collateral":[{"value":150,"haircut":0.2}]}""";
        var h = Handler(json);
        Assert.True((await h.ExecuteAsync(Stage("check_coverage"), Evt(CascadeFamily.Collateral), default)).Success);
        var hair = await h.ExecuteAsync(Stage("apply_haircuts"), Evt(CascadeFamily.Collateral), default);
        Assert.True(hair.Success, hair.Detail); // 150 * 0.8 = 120 ≥ 100
    }

    [Fact]
    public async Task Jubilee_approve_requires_legal_authority()
    {
        var noAuth = """{"track":"jubilee","eligible":true,"principal":100,"currency":"ZAR"}""";
        var h = Handler(noAuth);
        var r = await h.ExecuteAsync(Stage("approve"), Evt(CascadeFamily.Jubilee), default);
        Assert.False(r.Success);
        Assert.Contains("creditor-approval", r.Detail);

        var withAuth = """{"track":"jubilee","eligible":true,"principal":100,"currency":"ZAR","legalAuthorityRef":"LA-1","approvalSignatureRef":"sig:1"}""";
        var h2 = Handler(withAuth);
        var r2 = await h2.ExecuteAsync(Stage("approve"), Evt(CascadeFamily.Jubilee), default);
        Assert.True(r2.Success, r2.Detail);
    }

    [Fact]
    public async Task Jubilee_execute_requires_operator_evidence()
    {
        var json = """{"track":"jubilee","principal":100,"currency":"ZAR"}""";
        var h = Handler(json);
        var evt = new CascadeEvent("ev-2", null, "c2", CascadeFamily.Jubilee, "p", Array.Empty<string>(), DateTimeOffset.UtcNow);
        var r = await h.ExecuteAsync(Stage("execute"), evt, default);
        Assert.False(r.Success);
        Assert.Contains("operator-recorded", r.Detail);
    }

    [Fact]
    public async Task Federation_partial_ack_fails()
    {
        var json = """{"federationPeers":[{"peerId":"p1","acknowledged":true},{"peerId":"p2","acknowledged":false}]}""";
        var h = Handler(json);
        var r = await h.ExecuteAsync(Stage("federate_records"), Evt(CascadeFamily.SovereignFederation), default);
        Assert.False(r.Success);
        Assert.Contains("partial federation", r.Detail);
    }

    [Fact]
    public async Task Risk_limit_breach_detected_and_clean_passes()
    {
        var over = """{"exposureLimit":100,"exposures":[{"amount":200,"weight":1}]}""";
        var h = Handler(over);
        Assert.False((await h.ExecuteAsync(Stage("check_limits"), Evt(CascadeFamily.Risk), default)).Success);
        var findings = await h.ExecuteAsync(Stage("emit_findings"), Evt(CascadeFamily.Risk), default);
        Assert.True(findings.Success);
        Assert.Contains("limit-breach", findings.Detail);
    }

    [Fact]
    public async Task Unowned_stage_still_delegates_to_domain_fallback()
    {
        var h = Handler("{}");
        // "compose_seals" is owned by DomainCascadeHandler, not this handler.
        var stage = new CascadeStage("compose_seals", "compose_seals", 1, Array.Empty<string>());
        var r = await h.ExecuteAsync(stage, Evt(CascadeFamily.Harmonic), default);
        Assert.True(r.Success); // domain handler computes a real seal commitment
    }
}
