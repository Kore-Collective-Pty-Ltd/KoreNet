using System.Net;
using System.Net.Http.Json;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;
using KoreWorkflow.Fabric.Security;
using Microsoft.AspNetCore.Mvc.Testing;
using Microsoft.Data.SqlClient;
using Xunit;

namespace KoreWorkflow.Fabric.Tests;

/// <summary>Runs only when KWF_TEST_SQL points at a SQL Server instance; each run uses a throwaway database.</summary>
public sealed class SqlFactAttribute : FactAttribute
{
    public SqlFactAttribute()
    {
        if (string.IsNullOrWhiteSpace(Environment.GetEnvironmentVariable("KWF_TEST_SQL")))
        {
            Skip = "KWF_TEST_SQL not set";
        }
    }
}

[CollectionDefinition("mssql", DisableParallelization = true)]
public sealed class MssqlCollection;

[Collection("mssql")]
public sealed partial class MssqlIntegrationTests : IAsyncLifetime
{
    private const string LickKey = "integration-test-lick-key";
    private readonly string _connectionString;
    private readonly string _database = "kwf_it_" + Guid.NewGuid().ToString("N")[..12];
    private WebApplicationFactory<Program>? _host;
    private HttpClient _http = null!;

    public MssqlIntegrationTests()
    {
        var csb = new SqlConnectionStringBuilder(Environment.GetEnvironmentVariable("KWF_TEST_SQL") ?? "Server=.") { InitialCatalog = _database };
        _connectionString = csb.ConnectionString;
    }

    public Task InitializeAsync()
    {
        if (string.IsNullOrWhiteSpace(Environment.GetEnvironmentVariable("KWF_TEST_SQL")))
        {
            return Task.CompletedTask;
        }
        Environment.SetEnvironmentVariable("ConnectionStrings__WorkflowFabric", _connectionString);
        Environment.SetEnvironmentVariable("Fabric__Auth__LickHmacKey", LickKey);
        StartHost();
        return Task.CompletedTask;
    }

    public async Task DisposeAsync()
    {
        if (_host is null)
        {
            return;
        }
        await _host.DisposeAsync();
        SqlConnection.ClearAllPools();
        var master = new SqlConnectionStringBuilder(_connectionString) { InitialCatalog = "master" }.ConnectionString;
        await using var conn = new SqlConnection(master);
        await conn.OpenAsync();
        await using var cmd = new SqlCommand($"ALTER DATABASE [{_database}] SET SINGLE_USER WITH ROLLBACK IMMEDIATE; DROP DATABASE [{_database}]", conn);
        await cmd.ExecuteNonQueryAsync();
    }

    private void StartHost()
    {
        _host = new WebApplicationFactory<Program>();
        _http = _host.CreateClient();
    }

    private async Task RestartHostAsync()
    {
        await _host!.DisposeAsync();
        StartHost();
    }

    private static readonly Dictionary<string, object> Users = new()
    {
        ["alice"] = new { sub = "alice@kore", email = "alice@kore", tenant = "platform", roles = new[] { "workflow.operator" } },
        ["bob"] = new { sub = "bob@kore", email = "bob@kore", tenant = "platform", roles = new[] { "workflow.approver", "workflow.signer" } },
        ["carol"] = new { sub = "carol@kore", email = "carol@kore", tenant = "platform", roles = new[] { "superadmin" } },
        ["mallory"] = new { sub = "mallory@other", email = "mallory@other", tenant = "other-tenant", roles = new[] { "superadmin" } },
    };

    private async Task<(HttpStatusCode Status, JsonNode? Body, HttpResponseMessage Raw)> Call(
        string who, HttpMethod method, string sub, object? body = null, string? idempotencyKey = null)
    {
        var path = "/api/v1/workflow/" + sub;
        var raw = body is null ? [] : JsonSerializer.SerializeToUtf8Bytes(body);
        var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString();
        var nonce = Convert.ToHexStringLower(RandomNumberGenerator.GetBytes(16));
        var actor = Convert.ToBase64String(JsonSerializer.SerializeToUtf8Bytes(Users[who])).TrimEnd('=').Replace('+', '-').Replace('/', '_');
        var req = new HttpRequestMessage(method, path);
        if (body is not null)
        {
            req.Content = new ByteArrayContent(raw);
            req.Content.Headers.ContentType = new("application/json");
        }
        req.Headers.Add(LickAuthenticationHandler.SignatureHeader,
            LickAuthenticationHandler.Sign(LickKey, method.Method, path, ts, nonce, Convert.ToHexStringLower(SHA256.HashData(raw)), actor));
        req.Headers.Add(LickAuthenticationHandler.TimestampHeader, ts);
        req.Headers.Add(LickAuthenticationHandler.NonceHeader, nonce);
        req.Headers.Add(LickAuthenticationHandler.ActorHeader, actor);
        req.Headers.Add("X-Correlation-Id", "it-" + Guid.NewGuid().ToString("N")[..16]);
        if (idempotencyKey is not null)
        {
            req.Headers.Add("Idempotency-Key", idempotencyKey);
        }
        var resp = await _http.SendAsync(req);
        var text = await resp.Content.ReadAsStringAsync();
        return (resp.StatusCode, string.IsNullOrEmpty(text) ? null : JsonNode.Parse(text), resp);
    }

    private async Task<JsonNode> WaitForStatus(string runId, string status)
    {
        JsonNode? detail = null;
        for (var i = 0; i < 60; i++)
        {
            detail = (await Call("carol", HttpMethod.Get, $"runs/{runId}")).Body;
            if (detail?["run"]?["status"]?.GetValue<string>() == status)
            {
                return detail!;
            }
            await Task.Delay(250);
        }
        throw new Xunit.Sdk.XunitException($"run {runId} did not reach {status}: {detail?["run"]?.ToJsonString()}");
    }

    private async Task<JsonNode> OpenGate(string runId, string kind)
    {
        var gates = (await Call("carol", HttpMethod.Get, "gates")).Body!.AsArray();
        return gates.Single(g => g!["runId"]!.GetValue<string>() == runId && g["kind"]!.GetValue<string>() == kind)!;
    }

    private async Task<string> Start(string actionKey, object parameters, string? idem = null)
    {
        var (status, body, _) = await Call("alice", HttpMethod.Post, "runs", new { actionKey, parameters }, idem ?? Guid.NewGuid().ToString("N"));
        Assert.Equal(HttpStatusCode.Created, status);
        return body!["id"]!.GetValue<string>();
    }

    [SqlFact]
    public async Task Rejects_unsigned_and_uncorrelated_requests()
    {
        Assert.Equal(HttpStatusCode.Unauthorized, (await _http.GetAsync("/api/v1/workflow/me")).StatusCode);
        Assert.Equal(HttpStatusCode.BadRequest, (await _http.PostAsync("/api/v1/workflow/runs", null)).StatusCode);
        var ready = await _http.GetFromJsonAsync<JsonObject>("/readyz");
        Assert.Equal("ready", ready!["dependencies"]!["mssql"]!.GetValue<string>());
        Assert.StartsWith("activation-required", ready["dependencies"]!["eventBus"]!.GetValue<string>());
        var summary = await Call("alice", HttpMethod.Get, "summary");
        Assert.Equal(HttpStatusCode.OK, summary.Status);
        Assert.Equal("ready", summary.Body!["dependencies"]!["mssql"]!.GetValue<string>());
        Assert.StartsWith("activation-required", summary.Body["dependencies"]!["eventBus"]!.GetValue<string>());
    }

    [SqlFact]
    public async Task Idempotency_replays_same_run_and_rejects_changed_request()
    {
        var idem = Guid.NewGuid().ToString("N");
        var body = new { actionKey = "ops.notice.publish", parameters = new { title = "t", body = "b", severity = "info" } };
        var first = await Call("alice", HttpMethod.Post, "runs", body, idem);
        var replay = await Call("alice", HttpMethod.Post, "runs", body, idem);
        Assert.Equal(HttpStatusCode.Created, first.Status);
        Assert.Equal(HttpStatusCode.OK, replay.Status);
        Assert.Equal(first.Body!["id"]!.GetValue<string>(), replay.Body!["id"]!.GetValue<string>());
        var changed = await Call("alice", HttpMethod.Post, "runs",
            new { actionKey = "ops.notice.publish", parameters = new { title = "t2", body = "b", severity = "info" } }, idem);
        Assert.Equal(HttpStatusCode.Conflict, changed.Status);
        var missing = await Call("alice", HttpMethod.Post, "runs", body);
        Assert.Equal(HttpStatusCode.BadRequest, missing.Status);
    }

    [SqlFact]
    public async Task Approval_gate_survives_restart_and_enforces_separation_of_duties()
    {
        var runId = await Start("ops.notice.publish", new { title = "t", body = "b", severity = "info" });
        await WaitForStatus(runId, "AwaitingApproval");
        Assert.Equal(HttpStatusCode.Forbidden, (await Call("bob", HttpMethod.Post, "runs", new { actionKey = "ops.notice.publish" }, "x-" + runId)).Status);

        await RestartHostAsync();

        var gate = await OpenGate(runId, "Approval");
        var gateId = gate["id"]!.GetValue<string>();
        Assert.Equal(HttpStatusCode.Forbidden, (await Call("alice", HttpMethod.Post, $"gates/{gateId}/decision", new { approve = true })).Status);
        Assert.Equal(HttpStatusCode.NotFound, (await Call("mallory", HttpMethod.Post, $"gates/{gateId}/decision", new { approve = true })).Status);
        Assert.Equal(HttpStatusCode.OK, (await Call("bob", HttpMethod.Post, $"gates/{gateId}/decision", new { approve = true })).Status);
        var done = await WaitForStatus(runId, "Succeeded");
        Assert.NotEmpty(done["attempts"]!.AsArray());
        Assert.Empty((await Call("mallory", HttpMethod.Get, "runs")).Body!.AsArray());
    }

    [SqlFact]
    public async Task Signing_gate_requires_active_owned_key_and_valid_signature()
    {
        var runId = await Start("governance.attestation.record", new { subject = "s", statement = "x" });
        await WaitForStatus(runId, "AwaitingApproval");
        await Call("bob", HttpMethod.Post, $"gates/{(await OpenGate(runId, "Approval"))["id"]}/decision", new { approve = true });
        await WaitForStatus(runId, "AwaitingSignature");
        var gate = await OpenGate(runId, "Signing");
        var gateId = gate["id"]!.GetValue<string>();

        using var key = ECDsa.Create(ECCurve.NamedCurves.nistP256);
        var reg = await Call("bob", HttpMethod.Post, "signer-keys", new { publicKeySpki = Convert.ToBase64String(key.ExportSubjectPublicKeyInfo()) });
        Assert.Equal(HttpStatusCode.Created, reg.Status);
        var keyId = reg.Body!["id"]!.GetValue<string>();
        var sig = Convert.ToBase64String(key.SignData(Encoding.UTF8.GetBytes(gate["signingString"]!.GetValue<string>()), HashAlgorithmName.SHA256,
            DSASignatureFormat.IeeeP1363FixedFieldConcatenation));

        Assert.Equal(HttpStatusCode.Forbidden, (await Call("bob", HttpMethod.Post, $"gates/{gateId}/decision", new { approve = true, signerKeyId = keyId, signature = sig })).Status);
        Assert.Equal(HttpStatusCode.Forbidden, (await Call("bob", HttpMethod.Post, $"signer-keys/{keyId}/activate", new { })).Status);
        Assert.Equal(HttpStatusCode.OK, (await Call("carol", HttpMethod.Post, $"signer-keys/{keyId}/activate", new { })).Status);
        var forged = Convert.ToBase64String(new byte[64]);
        Assert.Equal(HttpStatusCode.BadRequest, (await Call("bob", HttpMethod.Post, $"gates/{gateId}/decision", new { approve = true, signerKeyId = keyId, signature = forged })).Status);
        Assert.Equal(HttpStatusCode.OK, (await Call("bob", HttpMethod.Post, $"gates/{gateId}/decision", new { approve = true, signerKeyId = keyId, signature = sig })).Status);
        await WaitForStatus(runId, "Succeeded");
    }

    [SqlFact]
    public async Task Exhausted_action_dead_letters_and_can_be_discarded_with_intact_audit_chain()
    {
        var runId = await Start("ops.service.probe", new { url = "https://example.com/health" });
        var detail = await WaitForStatus(runId, "DeadLettered");
        var dl = detail["deadLetters"]!.AsArray().Single()!;
        Assert.Equal("Open", dl["status"]!.GetValue<string>());
        Assert.Equal(HttpStatusCode.Forbidden, (await Call("alice", HttpMethod.Post, $"dead-letters/{dl["id"]}/discard", new { })).Status);
        Assert.Equal(HttpStatusCode.OK, (await Call("carol", HttpMethod.Post, $"dead-letters/{dl["id"]}/discard", new { })).Status);
        await WaitForStatus(runId, "Abandoned");
        var verify = (await Call("carol", HttpMethod.Get, "audit/verify")).Body!;
        Assert.True(verify["valid"]!.GetValue<bool>());
    }
}
