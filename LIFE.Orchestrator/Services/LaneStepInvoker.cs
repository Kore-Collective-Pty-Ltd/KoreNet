using System.Net.Http.Json;
using System.Text;
using System.Text.Json;
using LIFE.Orchestrator.Models;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace LIFE.Orchestrator.Services;

public interface ILaneStepInvoker
{
    Task<LaneStepResult> InvokeAsync(string step, LifeRequest request, CancellationToken ct);
}

/// <summary>
/// Invokes real downstream module HTTP endpoints for each L.I.F.E lane step.
/// </summary>
public sealed class LaneStepInvoker : ILaneStepInvoker
{
    private readonly IHttpClientFactory _httpClientFactory;
    private readonly IConfiguration _configuration;
    private readonly ILogger<LaneStepInvoker> _logger;

    private static readonly Dictionary<string, (string Method, string Path)> DefaultRoutes = new(StringComparer.OrdinalIgnoreCase)
    {
        ["KoreID.Authenticate"] = ("POST", "/api/koreid/authenticate"),
        ["KoreDiplomat.Validate"] = ("POST", "/api/diplomat/validate"),
        ["BRYAN.RiskScore"] = ("POST", "/bryan/risk/score"),
        ["KorePassport.Stamp"] = ("POST", "/api/passport/stamp"),
        ["KoreChain.Anchor"] = ("POST", "/api/v1/blockchain/anchor"),
        ["KoreDex.Price"] = ("GET", "/api/dex/price"),
        ["RailSync.Route"] = ("POST", "/api/railsync/route"),
        ["SATOSHI.Settle"] = ("POST", "/api/v1/settlement/execute"),
        ["KoreLedger.Post"] = ("POST", "/api/v1/ledger/post"),
        ["LAURA.Notify"] = ("POST", "/laura/notification"),
        ["KoreNet.Governance.Submit"] = ("POST", "/api/governance/submit"),
        ["KoreConsensus.Vote"] = ("POST", "/api/consensus/vote"),
        ["Healthcare.ClaimSubmit"] = ("POST", "/api/healthcare/claim"),
        ["Healthcare.Adjudicate"] = ("POST", "/api/healthcare/adjudicate"),
        ["UBI.Disburse"] = ("POST", "/api/ubi/disburse"),
        ["UBI.Enrol"] = ("POST", "/api/ubi/enrol"),
        ["UBI.Verify"] = ("POST", "/api/ubi/verify"),
        ["Education.Enrol"] = ("POST", "/api/education/enrol"),
        ["Education.IssueCredential"] = ("POST", "/api/education/credential"),
        ["Treaty.Register"] = ("POST", "/api/treaty/register"),
        ["Treaty.Activate"] = ("POST", "/api/treaty/activate"),
        ["SovereignGlobal.UN.Align"] = ("POST", "/api/sovereign-global/un/align"),
        ["SovereignGlobal.IMF.Sync"] = ("POST", "/api/sovereign-global/imf/sync"),
        ["SovereignGlobal.BIS.Assess"] = ("POST", "/api/sovereign-global/bis/assess"),
        ["SovereignGlobal.CentralBank.Interop"] = ("POST", "/api/sovereign-global/central-bank/interop"),
    };

    private static readonly Dictionary<string, string> DefaultServiceBases = new(StringComparer.OrdinalIgnoreCase)
    {
        ["KoreID"] = "http://koreid.korenet.svc:80",
        ["KoreDiplomat"] = "http://korenet-api.korenet.svc:80",
        ["BRYAN"] = "http://bryan.korenet.svc:80",
        ["KorePassport"] = "http://korenet-api.korenet.svc:80",
        ["KoreChain"] = "http://korechain-api.korenet.svc:80",
        ["KoreDex"] = "http://korenet-api.korenet.svc:80",
        ["RailSync"] = "http://railsync.korenet.svc:80",
        ["SATOSHI"] = "http://korenet-api.korenet.svc:80",
        ["KoreLedger"] = "http://fabric-data.korenet.svc:80",
        ["LAURA"] = "http://laura.korenet.svc:80",
        ["KoreNet"] = "http://korenet-api.korenet.svc:80",
        ["KoreConsensus"] = "http://korenet-api.korenet.svc:80",
        ["Healthcare"] = "http://koredoctor.korenet.svc:80",
        ["UBI"] = "http://korenet-api.korenet.svc:80",
        ["Education"] = "http://korenet-api.korenet.svc:80",
        ["Treaty"] = "http://eternal-gateway.korenet.svc:80",
        ["SovereignGlobal"] = "http://korenet-api.korenet.svc:80",
    };

    public LaneStepInvoker(
        IHttpClientFactory httpClientFactory,
        IConfiguration configuration,
        ILogger<LaneStepInvoker> logger)
    {
        _httpClientFactory = httpClientFactory;
        _configuration = configuration;
        _logger = logger;
    }

    public async Task<LaneStepResult> InvokeAsync(string step, LifeRequest request, CancellationToken ct)
    {
        var (module, op) = ParseStep(step);
        var baseUrl = ResolveServiceBase(module);
        var (method, path) = ResolveRoute(step, module, op);

        // TRUTH-ADOPT: durable outcome decision per lane step (the
        // OutcomeDecisionLog). Absent, conflicting or ambiguous authority
        // fails closed — the step is BLOCKED before any downstream call.
        var stepHash = LifeTruthGuards.StepInstructionHash(step, request);
        var stepVerdict = await LifeTruthGuards.RecordStepDecisionAsync(step, request, stepHash, ct);
        if (!stepVerdict.Allowed)
        {
            _logger.LogWarning(
                "life.lane.step.blocked correlationId={CorrelationId} step={Step} code={Code} detail={Detail}",
                request.CorrelationId, step, stepVerdict.Code, stepVerdict.Detail);
            return new LaneStepResult
            {
                StepName = step,
                Module = module,
                Status = "BLOCKED",
                Detail = $"blocked: outcome-decision — {stepVerdict.Code}: {stepVerdict.Detail}",
                ExecutedAt = DateTimeOffset.UtcNow,
            };
        }

        var client = _httpClientFactory.CreateClient("LifeLane");
        client.BaseAddress = new Uri(baseUrl.TrimEnd('/') + "/");

        var body = BuildRequestBody(request, module, op);
        HttpResponseMessage response;

        if (method == "GET")
        {
            response = await client.GetAsync(path.TrimStart('/'), ct);
        }
        else
        {
            using var content = new StringContent(body, Encoding.UTF8, "application/json");
            response = method == "PUT"
                ? await client.PutAsync(path.TrimStart('/'), content, ct)
                : await client.PostAsync(path.TrimStart('/'), content, ct);
        }

        var responseBody = await response.Content.ReadAsStringAsync(ct);
        if (!response.IsSuccessStatusCode)
        {
            _logger.LogWarning(
                "life.lane.step.failed correlationId={CorrelationId} step={Step} status={Status} body={Body}",
                request.CorrelationId, step, (int)response.StatusCode, responseBody);

            return new LaneStepResult
            {
                StepName = step,
                Module = module,
                Status = "ERROR",
                Detail = $"HTTP {(int)response.StatusCode}: {Truncate(responseBody, 512)}",
                ExecutedAt = DateTimeOffset.UtcNow,
            };
        }

        _logger.LogInformation(
            "life.lane.step.ok correlationId={CorrelationId} step={Step} status={Status}",
            request.CorrelationId, step, (int)response.StatusCode);

        return new LaneStepResult
        {
            StepName = step,
            Module = module,
            Status = "OK",
            Detail = Truncate(responseBody, 512),
            ExecutedAt = DateTimeOffset.UtcNow,
        };
    }

    private string ResolveServiceBase(string module)
    {
        var configured = _configuration[$"LifeOrchestrator:Services:{module}"]
            ?? _configuration[$"EcosystemServices:{module}:Url"];
        if (!string.IsNullOrWhiteSpace(configured))
            return configured;

        if (DefaultServiceBases.TryGetValue(module, out var defaultBase))
            return defaultBase;

        var slug = module.ToLowerInvariant().Replace('.', '-');
        return $"http://{slug}.korenet.svc:80";
    }

    private (string Method, string Path) ResolveRoute(string step, string module, string op)
    {
        var configuredMethod = _configuration[$"LifeOrchestrator:Operations:{step}:Method"];
        var configuredPath = _configuration[$"LifeOrchestrator:Operations:{step}:Path"];
        if (!string.IsNullOrWhiteSpace(configuredPath))
            return (configuredMethod ?? "POST", configuredPath);

        if (DefaultRoutes.TryGetValue(step, out var route))
            return route;

        return ("POST", $"/api/{module.ToLowerInvariant()}/{op.ToLowerInvariant()}");
    }

    private static string BuildRequestBody(LifeRequest request, string module, string op) =>
        JsonSerializer.Serialize(new
        {
            requestId = request.RequestId,
            correlationId = request.CorrelationId,
            lane = request.Lane,
            originCode = request.OriginCode,
            targetCode = request.TargetCode,
            module,
            operation = op,
            payload = request.Payload,
            riskBand = request.RiskBand,
            timestamp = DateTimeOffset.UtcNow,
        });

    private static (string module, string op) ParseStep(string step)
    {
        var idx = step.LastIndexOf('.');
        return idx < 0 ? (step, step) : (step[..idx], step[(idx + 1)..]);
    }

    private static string Truncate(string value, int max) =>
        value.Length <= max ? value : value[..max];
}
