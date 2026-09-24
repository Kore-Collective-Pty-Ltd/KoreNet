using System.Net.Http.Headers;
using System.Text;
using System.Text.Json;
using Microsoft.Extensions.Logging;

namespace KoreNet.Sentinel.SA.Core.Triggers;

public interface IKrptTriggerExecutor
{
    Task<KrptTriggerResult> ExecuteAsync(KrptTriggerRequest request, CancellationToken ct = default);
}

public sealed class KrptTriggerExecutor : IKrptTriggerExecutor
{
    private readonly ILogger<KrptTriggerExecutor> _logger;
    private readonly HttpClient? _http;
    private readonly string? _apiBaseUrl;

    public KrptTriggerExecutor(
        ILogger<KrptTriggerExecutor> logger,
        HttpClient? httpClient = null,
        string? koreNetApiUrl = null)
    {
        _logger = logger;
        _http = httpClient;
        _apiBaseUrl = koreNetApiUrl;
    }

    public async Task<KrptTriggerResult> ExecuteAsync(KrptTriggerRequest request, CancellationToken ct = default)
    {
        var correlationId = string.IsNullOrEmpty(request.CorrelationId)
            ? Guid.CreateVersion7().ToString() : request.CorrelationId;

        _logger.LogInformation(
            "KRPT trigger executing: {TriggerId}, actor={Actor}, correlation={CorrelationId}, requiresApproval={RequiresApproval}",
            request.TriggerId, request.Actor, correlationId, request.RequiresApproval);

        if (request.RequiresApproval)
        {
            _logger.LogInformation("KRPT trigger {TriggerId} requires approval (policy: {PolicyKey})",
                request.TriggerId, request.ApprovalPolicyKey);
        }

        var result = request.TriggerId switch
        {
            KrptTriggerDefinitions.RunTransaction => await RunTransactionAsync(request, correlationId, ct),
            KrptTriggerDefinitions.RunSweep => NotWired(request, correlationId, "/sa/remediation/sweep"),
            KrptTriggerDefinitions.CaseOpen => NotWired(request, correlationId, "/cases/create"),
            KrptTriggerDefinitions.CaseEscalateBankPosting => NotWired(request, correlationId, "/cases/{caseId}/escalate/bank-posting"),
            KrptTriggerDefinitions.HoldClassifyCompliance => NotWired(request, correlationId, "/compliance/holds/classify"),
            KrptTriggerDefinitions.ChannelRefreshInternal => NotWired(request, correlationId, "/channel/refresh"),
            _ => new KrptTriggerResult
            {
                TriggerId = request.TriggerId, Success = false,
                Status = "UNKNOWN_TRIGGER", Details = $"Unknown trigger: {request.TriggerId}",
                CorrelationId = correlationId
            }
        };

        _logger.LogInformation("KRPT trigger {TriggerId} completed: status={Status}, success={Success}",
            request.TriggerId, result.Status, result.Success);

        return result;
    }

    private const string RemediationRunEndpoint = "/sa/remediation/run";

    private async Task<KrptTriggerResult> RunTransactionAsync(KrptTriggerRequest req, string correlationId, CancellationToken ct)
    {
        if (_http is null || string.IsNullOrWhiteSpace(_apiBaseUrl))
        {
            return Refuse(req, correlationId, RemediationRunEndpoint, "NOT_CONFIGURED",
                "No KoreNet API client configured; remediation was not invoked.");
        }

        if (!req.Parameters.TryGetValue("transactionId", out var rawTxnId) || !Guid.TryParse(rawTxnId, out var txnId))
        {
            return Refuse(req, correlationId, RemediationRunEndpoint, "INVALID_REQUEST",
                "Parameter 'transactionId' is missing or is not a GUID.");
        }

        // Endpoint is [Authorize]; forwarding the caller's token keeps the catalog's sa-ops/sa-admin RBAC in force.
        if (string.IsNullOrWhiteSpace(req.BearerToken))
        {
            return Refuse(req, correlationId, RemediationRunEndpoint, "UNAUTHORIZED",
                "No bearer token supplied; the remediation endpoint requires the caller's authorization.");
        }

        var payload = JsonSerializer.Serialize(new
        {
            transactionId = txnId,
            actor = req.Actor,
            reason = req.Reason,
            correlationId
        });

        using var message = new HttpRequestMessage(HttpMethod.Post, BuildUri(RemediationRunEndpoint))
        {
            Content = new StringContent(payload, Encoding.UTF8, "application/json")
        };
        message.Headers.Authorization = new AuthenticationHeaderValue("Bearer", req.BearerToken);

        try
        {
            using var response = await _http.SendAsync(message, ct);
            var body = await response.Content.ReadAsStringAsync(ct);

            if (!response.IsSuccessStatusCode)
            {
                return Refuse(req, correlationId, RemediationRunEndpoint, "UPSTREAM_FAILED",
                    $"Remediation endpoint returned HTTP {(int)response.StatusCode}.");
            }

            // EXECUTED, not SUCCEEDED: the pipeline also returns 200 when it finds blockers.
            return new KrptTriggerResult
            {
                TriggerId = req.TriggerId,
                Success = true,
                Status = "EXECUTED",
                Details = $"Remediation pipeline invoked for transaction {txnId}; see response for the outcome.",
                OutputLinks = new Dictionary<string, string>
                {
                    ["endpoint"] = RemediationRunEndpoint,
                    ["transaction_id"] = txnId.ToString(),
                    ["response"] = body
                },
                CorrelationId = correlationId
            };
        }
        catch (Exception ex) when (ex is HttpRequestException or TaskCanceledException)
        {
            _logger.LogError(ex, "Remediation call failed for {TxnId}, correlation {CorrelationId}", txnId, correlationId);
            return Refuse(req, correlationId, RemediationRunEndpoint, "UPSTREAM_UNREACHABLE",
                $"Remediation endpoint could not be reached: {ex.Message}");
        }
    }

    private Uri BuildUri(string relativePath) =>
        new(new Uri(_apiBaseUrl!.TrimEnd('/') + "/"), relativePath.TrimStart('/'));

    /// <summary>
    /// These triggers are not wired to their endpoints. Reporting DISPATCHED here would assert
    /// remediation that never ran.
    /// </summary>
    private static KrptTriggerResult NotWired(KrptTriggerRequest req, string correlationId, string intendedEndpoint) =>
        Refuse(req, correlationId, intendedEndpoint, "NOT_IMPLEMENTED",
            $"No work performed. '{req.TriggerId}' is not wired to {intendedEndpoint}.");

    private static KrptTriggerResult Refuse(
        KrptTriggerRequest req, string correlationId, string endpoint, string status, string details)
    {
        var links = new Dictionary<string, string> { ["intended_endpoint"] = endpoint };
        if (req.RequiresApproval)
        {
            links["approval_required"] = "true";
        }

        return new KrptTriggerResult
        {
            TriggerId = req.TriggerId,
            Success = false,
            Status = status,
            Details = details,
            OutputLinks = links,
            CorrelationId = correlationId
        };
    }
}
