using System.Net;
using System.Security.Claims;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json.Nodes;
using KoreWorkflow.Fabric.Actions;
using KoreWorkflow.Fabric.Actions.BuiltIn;
using KoreWorkflow.Fabric.Security;
using KoreWorkflow.Fabric.Services;
using Microsoft.Extensions.DependencyInjection;
using Xunit;

namespace KoreWorkflow.Fabric.Tests;

public class ActionRegistryTests
{
    private sealed class StubAction(FabricActionDescriptor d) : IFabricAction
    {
        public FabricActionDescriptor Descriptor { get; } = d;
        public Task<FabricActionResult> ExecuteAsync(FabricActionContext context, CancellationToken cancellationToken) =>
            throw new NotSupportedException();
    }

    private static FabricActionDescriptor Desc(string key = "ops.test.action", bool financial = false, int approvals = 0) => new()
    {
        Key = key, DisplayName = "t", Description = "t", Category = "ops", HasFinancialEffect = financial, RequiredApprovals = approvals,
        Parameters = [new FabricParameter("target", "string", true, "target", MaxLength: 8)],
    };

    [Fact]
    public void Rejects_financial_effect_actions()
    {
        var ex = Assert.Throws<InvalidOperationException>(() => new FabricActionRegistry([new StubAction(Desc(financial: true))]));
        Assert.Contains("financial", ex.Message, StringComparison.OrdinalIgnoreCase);
    }

    [Theory]
    [InlineData("Bad.Key")]
    [InlineData("single")]
    [InlineData("ops..x")]
    public void Rejects_malformed_keys(string key) =>
        Assert.Throws<InvalidOperationException>(() => new FabricActionRegistry([new StubAction(Desc(key))]));

    [Fact]
    public void Rejects_duplicate_keys() =>
        Assert.Throws<InvalidOperationException>(() => new FabricActionRegistry([new StubAction(Desc()), new StubAction(Desc())]));

    [Fact]
    public void Validates_parameters()
    {
        var d = Desc();
        Assert.NotNull(FabricActionRegistry.ValidateParameters(d, new JsonObject()).Error);
        Assert.NotNull(FabricActionRegistry.ValidateParameters(d, new JsonObject { ["target"] = "x", ["extra"] = 1 }).Error);
        Assert.NotNull(FabricActionRegistry.ValidateParameters(d, new JsonObject { ["target"] = "much-too-long" }).Error);
        Assert.NotNull(FabricActionRegistry.ValidateParameters(d, new JsonObject { ["target"] = 5 }).Error);
        var (ok, err) = FabricActionRegistry.ValidateParameters(d, new JsonObject { ["target"] = "svc" });
        Assert.Null(err);
        Assert.Equal("svc", ok!["target"]!.GetValue<string>());
    }

    [Fact]
    public void Built_in_actions_register_and_carry_no_financial_effect()
    {
        var registry = new FabricActionRegistry([
            new ServiceProbeAction(new NoHttp(), new ProbeOptions()), new OperationalNoticeAction(), new GovernanceAttestationAction(),
            new TeamsChannelPostAction(new NoHttp(), new TeamsOptions()),
        ]);
        Assert.Equal(4, registry.All.Count);
        Assert.Equal(1, registry.Find("ops.teams.channel.post")!.Descriptor.RequiredApprovals);
        Assert.All(registry.All, a => Assert.False(a.Descriptor.HasFinancialEffect));
        Assert.Equal(1, registry.Find("governance.attestation.record")!.Descriptor.RequiredSignatures);
    }

    private sealed class NoHttp : IHttpClientFactory
    {
        public HttpClient CreateClient(string name) => throw new NotSupportedException();
    }
}

public class ProbeAllowListTests
{
    [Theory]
    [InlineData("api.korenet.cloud", true)]
    [InlineData("korenet.cloud.evil.com", false)]
    [InlineData("evilkorenet.cloud", false)]
    [InlineData("svc.ns.svc.cluster.local", true)]
    [InlineData("example.com", false)]
    public void Matches_exact_hosts_and_dot_suffixes(string host, bool allowed) =>
        Assert.Equal(allowed, ServiceProbeAction.IsAllowed(host, [".korenet.cloud", ".svc.cluster.local"]));
}

public class TeamsChannelPostTests
{
    [Theory]
    [InlineData("https://korecollective.webhook.office.com/webhookb2/abc", true)]
    [InlineData("https://prod-01.westeurope.logic.azure.com/workflows/x", true)]
    [InlineData("https://default1.environment.api.powerplatform.com/powerautomate/x", true)]
    [InlineData("http://korecollective.webhook.office.com/webhookb2/abc", false)]
    [InlineData("https://webhook.office.com.evil.com/x", false)]
    [InlineData("https://example.com/x", false)]
    public void Accepts_only_https_teams_webhook_hosts(string url, bool allowed) =>
        Assert.Equal(allowed, TeamsChannelPostAction.IsAllowedWebhook(new Uri(url)));

    [Theory]
    [InlineData(HttpStatusCode.InternalServerError, FabricActionOutcome.TransientFailure)]
    [InlineData(HttpStatusCode.TooManyRequests, FabricActionOutcome.TransientFailure)]
    [InlineData(HttpStatusCode.BadRequest, FabricActionOutcome.PermanentFailure)]
    public async Task Classifies_webhook_failures(HttpStatusCode status, FabricActionOutcome expected)
    {
        var handler = new StubHandler(status);
        var action = new TeamsChannelPostAction(new StubHttp(handler),
            new TeamsOptions { Channels = { ["ops"] = "https://kc.webhook.office.com/webhookb2/abc" } });
        var result = await action.ExecuteAsync(Context(new JsonObject { ["channel"] = "ops", ["title"] = "t", ["body"] = "b" }), default);
        Assert.Equal(expected, result.Outcome);
        Assert.Equal("corr-1", handler.Correlation);
        Assert.Contains("correlationId=corr-1", handler.Body);
    }

    [Fact]
    public async Task Unconfigured_channel_reports_activation_dependency_without_calling_out()
    {
        var handler = new StubHandler(HttpStatusCode.OK);
        var action = new TeamsChannelPostAction(new StubHttp(handler), new TeamsOptions());
        var result = await action.ExecuteAsync(Context(new JsonObject { ["channel"] = "ops", ["title"] = "t", ["body"] = "b" }), default);
        Assert.Equal(FabricActionOutcome.PermanentFailure, result.Outcome);
        Assert.Equal("activation-required: Fabric:Teams:Channels:ops", result.Error);
        Assert.Null(handler.Body);
    }

    private static FabricActionContext Context(JsonObject parameters) => new()
    {
        RunId = Guid.NewGuid(), TenantId = "", CorrelationId = "corr-1", InitiatedBy = "op@kore",
        Attempt = 1, Parameters = parameters, Services = new ServiceCollection().BuildServiceProvider(),
    };

    private sealed class StubHttp(HttpMessageHandler handler) : IHttpClientFactory
    {
        public HttpClient CreateClient(string name) => new(handler, disposeHandler: false);
    }

    private sealed class StubHandler(HttpStatusCode status) : HttpMessageHandler
    {
        public string? Body { get; private set; }
        public string? Correlation { get; private set; }

        protected override async Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken ct)
        {
            Body = await request.Content!.ReadAsStringAsync(ct);
            Correlation = request.Headers.GetValues("X-Correlation-Id").Single();
            return new HttpResponseMessage(status);
        }
    }
}

public class DigestTests
{
    [Fact]
    public void Is_independent_of_key_order_but_not_array_order()
    {
        Assert.Equal(Digest.Of(JsonNode.Parse("""{"a":1,"b":{"y":2,"x":[1,2]}}""")),
            Digest.Of(JsonNode.Parse("""{"b":{"x":[1,2],"y":2},"a":1}""")));
        Assert.NotEqual(Digest.Of(JsonNode.Parse("""{"x":[1,2]}""")), Digest.Of(JsonNode.Parse("""{"x":[2,1]}""")));
    }
}

public class SecurityTests
{
    [Fact]
    public void Lick_signature_matches_portal_contract()
    {
        // Same vector is asserted in services/command-dashboard/test_workflow_fabric.py.
        var bodyHash = Convert.ToHexStringLower(SHA256.HashData(Encoding.UTF8.GetBytes("{\"a\":1}")));
        var sig = LickAuthenticationHandler.Sign("k", "post", "/api/v1/workflow/runs", "1700000000", "n0nce", bodyHash, "YWN0b3I");
        Assert.Equal("637b6aff52b076f564abb36f4e0fe529bff27f843f0312649aefcdde67248858", sig);
        Assert.Equal(sig, LickAuthenticationHandler.Sign("k", "POST", "/api/v1/workflow/runs", "1700000000", "n0nce", bodyHash, "YWN0b3I"));
        Assert.NotEqual(sig, LickAuthenticationHandler.Sign("k2", "POST", "/api/v1/workflow/runs", "1700000000", "n0nce", bodyHash, "YWN0b3I"));
    }

    [Fact]
    public void Signature_verifier_accepts_p1363_and_der_and_rejects_tampering()
    {
        using var key = ECDsa.Create(ECCurve.NamedCurves.nistP256);
        var spki = Convert.ToBase64String(key.ExportSubjectPublicKeyInfo());
        Assert.True(SignatureVerifier.TryImport(spki, out _));
        var gate = Guid.NewGuid();
        var data = Encoding.UTF8.GetBytes(SignatureVerifier.SigningString(gate, "abc"));
        var p1363 = Convert.ToBase64String(key.SignData(data, HashAlgorithmName.SHA256, DSASignatureFormat.IeeeP1363FixedFieldConcatenation));
        var der = Convert.ToBase64String(key.SignData(data, HashAlgorithmName.SHA256, DSASignatureFormat.Rfc3279DerSequence));
        Assert.True(SignatureVerifier.Verify(spki, gate, "abc", p1363));
        Assert.True(SignatureVerifier.Verify(spki, gate, "abc", der));
        Assert.False(SignatureVerifier.Verify(spki, gate, "abd", p1363));
        Assert.False(SignatureVerifier.Verify(spki, Guid.NewGuid(), "abc", p1363));
        Assert.False(SignatureVerifier.Verify(spki, gate, "abc", "not-base64!"));
        Assert.Matches("^kwf-sign-v1:[0-9a-f-]{36}:abc$", SignatureVerifier.SigningString(gate, "abc"));
    }

    [Fact]
    public void Rejects_non_p256_keys()
    {
        using var key = ECDsa.Create(ECCurve.NamedCurves.nistP384);
        Assert.False(SignatureVerifier.TryImport(Convert.ToBase64String(key.ExportSubjectPublicKeyInfo()), out _));
    }

    [Fact]
    public void Unknown_roles_grant_nothing_and_superadmin_maps_to_admin()
    {
        Assert.Empty(FabricActor.MapRoles(["m365_user", "viewer"]));
        Assert.Contains(FabricRoles.Admin, FabricActor.MapRoles(["superadmin"]));
        Assert.DoesNotContain(FabricRoles.Admin, FabricActor.MapRoles(["portal_admin"]));
        var actor = FabricActor.From(new ClaimsPrincipal(new ClaimsIdentity([new Claim("sub", "a@k"), new Claim("roles", "approver")], "t")));
        Assert.True(actor.Has(FabricRoles.Approver));
        Assert.False(actor.Has(FabricRoles.Signer));
    }
}
