using Common.Fabric.Security;
using System.Security.Claims;
using Microsoft.Bot.Builder;
using Microsoft.Bot.Connector.Authentication;
using Microsoft.Bot.Schema;
using Microsoft.Bot.Schema.Teams;
using Newtonsoft.Json.Linq;

namespace MSTeamsNotification.Module.Services;

/// <summary>
/// Routes KoreNet 777 Adaptive Card invokes to the evidence-gated FastAPI
/// orchestration surface. The card is never execution authority: the backend
/// evaluates evidence, identity, registry and PNR gates and returns a status
/// card/runbook boundary. Tenant binding and delegated token acquisition happen
/// here so the backend does not trust client-supplied Teams identity fields.
/// </summary>
public sealed class TeamsRelease777InvokeHandler(IConfiguration configuration, IHttpClientFactory clients,
    SentinelCardAuditPublisher audit, ILickSigner lickSigner, ILogger<TeamsRelease777InvokeHandler> logger)
{
    private static readonly HashSet<string> SupportedVerbs = new(StringComparer.OrdinalIgnoreCase)
    {
        "korenet.777.full.auto",
        "korenet.777.status",
        "korenet.777.bootstrap",
        "korenet.777.auto_go_live",
        "korenet.sas.evidencepac.evaluate",
        "korenet.sas.evidencepac.go_live",
        "korenet.sas.transaction.execute",
        "korenet.sas.transaction.receipt",
        "korenet.sovereign.bank.install",
        "korenet.sovereign.bank.go_live"
    };

    public async Task<InvokeResponse?> TryHandleAsync(ITurnContext<IInvokeActivity> turn, CancellationToken cancellationToken)
    {
        if (turn.Activity.Name != "adaptiveCard/action") return null;
        var value = JObject.FromObject(turn.Activity.Value ?? new { });
        var action = value["action"] as JObject;
        var data = action?["data"] as JObject ?? new JObject();
        var verb = Text(action?["verb"]) ?? Text(data["action"]);
        var actionType = Text(action?["type"]);
        if ((actionType != "Action.Execute" && actionType != "Action.Submit") || string.IsNullOrWhiteSpace(verb)
            || !SupportedVerbs.Contains(verb)) return null;
        if (actionType == "Action.Submit" && Text(data["action"]) != verb) return null;

        var identity = turn.TurnState.Get<ClaimsIdentity>(BotAdapter.BotIdentityKey);
        var tenantId = configuration["Teams:Release777:TenantId"]
            ?? configuration["Teams:ApprovalBridge:TenantId"]
            ?? configuration["MicrosoftAppTenantId"];
        var actualTenant = turn.Activity.GetChannelData<TeamsChannelData>()?.Tenant?.Id;
        if (identity?.IsAuthenticated != true || !Guid.TryParse(tenantId, out var tenant)
            || !Guid.TryParse(actualTenant, out var activityTenant) || tenant != activityTenant
            || !Guid.TryParse(turn.Activity.From?.AadObjectId, out var actor) || actor == Guid.Empty)
            return Error(403, "Authenticated tenant-bound Teams activity required");

        var connection = configuration["Teams:Release777:OAuthConnectionName"]
            ?? configuration["Teams:ApprovalBridge:OAuthConnectionName"];
        var endpoint = verb is "korenet.sovereign.bank.install" or "korenet.sovereign.bank.go_live"
            ? configuration["Teams:SovereignBank:Endpoint"]
            : configuration["Teams:Release777:Endpoint"];
        if (string.IsNullOrWhiteSpace(connection) || !Uri.TryCreate(endpoint, UriKind.Absolute, out var uri)
            || uri.Scheme != Uri.UriSchemeHttps || !string.IsNullOrEmpty(uri.UserInfo)
            || !string.IsNullOrEmpty(uri.Query) || !string.IsNullOrEmpty(uri.Fragment)
            || (verb is "korenet.sovereign.bank.install" or "korenet.sovereign.bank.go_live"
                ? uri.AbsolutePath != "/api/korenet/orchestrator/sovereign-bank/invoke"
                : uri.AbsolutePath != "/api/korenet/orchestrator/release777/invoke"))
            return Error(503, "Orchestrator configuration is incomplete");
        var tokens = turn.TurnState.Get<UserTokenClient>();
        if (tokens is null) return Error(503, "Bot delegated token service unavailable");

        var correlationText = Text(data["correlationId"]) ?? Text(value["correlationId"]);
        if (!Guid.TryParse(correlationText, out var correlationId) || correlationId == Guid.Empty)
            correlationId = Guid.NewGuid();

        try
        {
            var token = await tokens.GetUserTokenAsync(turn.Activity.From.Id, connection, turn.Activity.ChannelId,
                null, cancellationToken);
            if (string.IsNullOrEmpty(token?.Token))
            {
                var signIn = await tokens.GetSignInResourceAsync(connection, (Activity)turn.Activity, null, cancellationToken);
                return new InvokeResponse { Status = 200, Body = new { statusCode = 401,
                    type = "application/vnd.microsoft.activity.loginRequest",
                    value = new { text = "Sign in to evaluate the KoreNet 777 orchestration gates", connectionName = connection,
                        buttons = new[] { new { type = "signin", title = "Sign in", value = signIn.SignInLink } } } } };
            }

            data["actorAadId"] = actor.ToString("D");
            data["correlationId"] = correlationId.ToString("D");
            data.Remove("actorGroups");
            data.Remove("actorDisplayName");
            data.Remove("actorUpn");
            value["actorAadId"] = actor.ToString("D");
            value["correlationId"] = correlationId.ToString("D");
            value.Remove("actorGroups");
            value.Remove("actorDisplayName");
            value.Remove("actorUpn");
            if (action is not null) action["data"] = data;
            var payload = new JObject { ["type"] = "invoke", ["name"] = "adaptiveCard/action", ["value"] = value };
            var bodyText = payload.ToString(Newtonsoft.Json.Formatting.None);
            var lickTimestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            using var request = new HttpRequestMessage(HttpMethod.Post, uri);
            // The delegated token proves user sign-in to the bot, but it is not
            // forwarded onward. The backend trusts only the LICK-signed service
            // call plus the tenant-bound actor id injected by this handler.
            request.Headers.Add("X-Correlation-ID", correlationId.ToString("D"));
            request.Headers.Add("x-lick-ts", lickTimestamp.ToString());
            request.Headers.Add("x-lick-sig", lickSigner.Sign(bodyText, lickTimestamp));
            request.Headers.Add("x-lick-variant", "msteams-release777");
            request.Content = new StringContent(bodyText, System.Text.Encoding.UTF8, "application/json");
            using var response = await clients.CreateClient("TeamsRelease777").SendAsync(request, cancellationToken);
            await audit.PublishCardActionAsync("release777.orchestration", correlationId.ToString("D"),
                new Dictionary<string, string?> { ["verb"] = verb,
                    ["httpStatus"] = ((int)response.StatusCode).ToString(), ["tenantId"] = tenant.ToString("D") }, cancellationToken);
            if (!response.IsSuccessStatusCode) return Error((int)response.StatusCode, "Release777 orchestration service rejected the request");
            var body = JObject.Parse(await response.Content.ReadAsStringAsync(cancellationToken));
            if (body["statusCode"]?.Type != JTokenType.Integer || body["type"]?.Type != JTokenType.String)
                return Error(502, "Invalid Release777 orchestration service response");
            return new InvokeResponse { Status = 200, Body = body };
        }
        catch (Exception exception) when (exception is not OperationCanceledException || !cancellationToken.IsCancellationRequested)
        {
            logger.LogError("Release777 bridge failed; correlationId={CorrelationId} source=msteams-release777-bridge severity=HIGH timestampUtc={TimestampUtc} errorType={ErrorType}",
                correlationId, DateTime.UtcNow, exception.GetType().Name);
            await audit.PublishCardActionAsync("release777.orchestration.failed", correlationId.ToString("D"),
                new Dictionary<string, string?> { ["errorType"] = exception.GetType().Name, ["verb"] = verb }, cancellationToken);
            return Error(502, "Release777 evaluation result is unknown; inspect the audit event before retrying");
        }
    }

    private static string? Text(JToken? token) => token?.Type == JTokenType.String ? token.Value<string>() : null;

    private static InvokeResponse Error(int status, string message) => new() { Status = 200,
        Body = new { statusCode = status, type = "application/vnd.microsoft.error", value = new { code = "Release777Bridge", message } } };
}
