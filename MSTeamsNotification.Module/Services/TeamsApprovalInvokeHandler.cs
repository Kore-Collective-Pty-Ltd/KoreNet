using System.Net.Http.Headers;
using System.Security.Claims;
using Microsoft.Bot.Builder;
using Microsoft.Bot.Connector.Authentication;
using Microsoft.Bot.Schema;
using Microsoft.Bot.Schema.Teams;
using Newtonsoft.Json.Linq;

namespace MSTeamsNotification.Module.Services;

public sealed class TeamsApprovalInvokeHandler(IConfiguration configuration, IHttpClientFactory clients,
    SentinelCardAuditPublisher audit, ILogger<TeamsApprovalInvokeHandler> logger)
{
    public async Task<InvokeResponse?> TryHandleAsync(ITurnContext<IInvokeActivity> turn, CancellationToken cancellationToken)
    {
        if (turn.Activity.Name != "adaptiveCard/action") return null;
        var value = JObject.FromObject(turn.Activity.Value ?? new { });
        var action = value["action"] as JObject;
        var data = action?["data"] as JObject;
        var verb = Text(action?["verb"]);
        if (Text(action?["type"]) != "Action.Execute"
            || verb is not ("approve" or "reject" or "request-changes") || Text(data?["action"]) != verb
            || !Guid.TryParse(Text(data?["approvalId"]), out var approvalId)) return null;
        if (!Guid.TryParse(Text(data?["correlationId"]), out var correlationId) || correlationId == Guid.Empty)
            return Error(400, "Approval correlation is required");

        var identity = turn.TurnState.Get<ClaimsIdentity>(BotAdapter.BotIdentityKey);
        var tenantId = configuration["Teams:ApprovalBridge:TenantId"];
        var actualTenant = turn.Activity.GetChannelData<TeamsChannelData>()?.Tenant?.Id;
        if (identity?.IsAuthenticated != true || !Guid.TryParse(tenantId, out var tenant)
            || !Guid.TryParse(actualTenant, out var activityTenant) || tenant != activityTenant
            || !Guid.TryParse(turn.Activity.From?.AadObjectId, out var actor) || actor == Guid.Empty)
            return Error(403, "Authenticated tenant-bound Teams activity required");
        var connection = configuration["Teams:ApprovalBridge:OAuthConnectionName"];
        var endpoint = configuration["Teams:ApprovalBridge:Endpoint"];
        if (string.IsNullOrWhiteSpace(connection) || !Uri.TryCreate(endpoint, UriKind.Absolute, out var uri)
            || uri.Scheme != Uri.UriSchemeHttps || !string.IsNullOrEmpty(uri.UserInfo)
            || !string.IsNullOrEmpty(uri.Query) || !string.IsNullOrEmpty(uri.Fragment)
            || uri.AbsolutePath != "/api/teams/approval-bridge/invoke")
            return Error(503, "Approval bridge configuration is incomplete");
        var tokens = turn.TurnState.Get<UserTokenClient>();
        if (tokens is null) return Error(503, "Bot delegated token service unavailable");

        try
        {
            var token = await tokens.GetUserTokenAsync(turn.Activity.From.Id, connection, turn.Activity.ChannelId,
                null, cancellationToken);
            if (string.IsNullOrEmpty(token?.Token))
            {
                var signIn = await tokens.GetSignInResourceAsync(connection, (Activity)turn.Activity, null, cancellationToken);
                return new InvokeResponse { Status = 200, Body = new { statusCode = 401,
                    type = "application/vnd.microsoft.activity.loginRequest",
                    value = new { text = "Sign in to review this approval", connectionName = connection,
                        buttons = new[] { new { type = "signin", title = "Sign in", value = signIn.SignInLink } } } } };
            }
            data!["actorAadId"] = actor.ToString("D");
            data.Remove("actorGroups");
            data.Remove("actorDisplayName");
            var payload = new JObject { ["type"] = "invoke", ["name"] = "adaptiveCard/action", ["value"] = value };
            using var request = new HttpRequestMessage(HttpMethod.Post, uri);
            request.Headers.Authorization = new AuthenticationHeaderValue("Bearer", token.Token);
            request.Headers.Add("X-Correlation-ID", correlationId.ToString("D"));
            request.Content = new StringContent(payload.ToString(Newtonsoft.Json.Formatting.None), System.Text.Encoding.UTF8, "application/json");
            using var response = await clients.CreateClient("TeamsApprovalBridge").SendAsync(request, cancellationToken);
            await audit.PublishCardActionAsync("approval.bridge", correlationId.ToString("D"),
                new Dictionary<string, string?> { ["approvalId"] = approvalId.ToString("D"),
                    ["httpStatus"] = ((int)response.StatusCode).ToString(), ["tenantId"] = tenant.ToString("D") }, cancellationToken);
            if (!response.IsSuccessStatusCode) return Error((int)response.StatusCode, "Approval service rejected the request");
            var body = JObject.Parse(await response.Content.ReadAsStringAsync(cancellationToken));
            if (body["statusCode"]?.Type != JTokenType.Integer || body["type"]?.Type != JTokenType.String)
                return Error(502, "Invalid approval service response");
            return new InvokeResponse { Status = 200, Body = body };
        }
        catch (Exception exception) when (exception is not OperationCanceledException || !cancellationToken.IsCancellationRequested)
        {
            logger.LogError("Approval bridge failed; correlationId={CorrelationId} source=msteams-approval-bridge severity=HIGH timestampUtc={TimestampUtc} errorType={ErrorType}",
                correlationId, DateTime.UtcNow, exception.GetType().Name);
            await audit.PublishCardActionAsync("approval.bridge.failed", correlationId.ToString("D"),
                new Dictionary<string, string?> { ["errorType"] = exception.GetType().Name }, cancellationToken);
            return Error(502, "Approval response is unknown; inspect the stored decision before retrying");
        }
    }

    private static string? Text(JToken? token) => token?.Type == JTokenType.String ? token.Value<string>() : null;

    private static InvokeResponse Error(int status, string message) => new() { Status = 200,
        Body = new { statusCode = status, type = "application/vnd.microsoft.error", value = new { code = "ApprovalBridge", message } } };
}