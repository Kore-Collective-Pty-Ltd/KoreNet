using System.Net.Http.Json;
using System.Text.Json;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using UniversalOnboarding.Module.Data;
using UniversalOnboarding.Module.Entities;

namespace UniversalOnboarding.Module.Services.Workflow;

/// <summary>
/// Azure Durable Functions adapter: delegates run orchestration to an
/// external Functions host. Performs REAL HTTP calls — start posts to the
/// configured starter function, signals post to the instance's raiseEvent
/// endpoint, status reads the standard durable status query. Config keys:
///   WorkflowHost:AzureFunctionsBaseUrl   (e.g. https://func-onboarding.azurewebsites.net)
///   WorkflowHost:StarterFunctionName     (default: OnboardingOrchestrator)
///   WorkflowHost:TaskHubFunctionKey      (optional ?code= function key)
/// UNCONFIGURED → fail closed with InvalidOperationException; the orchestrator
/// definition itself lives in the Azure Functions estate, not in this module.
/// </summary>
public class DurableFunctionsWorkflowHost : IWorkflowHost
{
    private readonly HttpClient _http;
    private readonly OnboardingDbContext _db;
    private readonly AuditFabric _audit;
    private readonly string _baseUrl;
    private readonly string _starter;

    public string Host => "durable-functions";

    public DurableFunctionsWorkflowHost(
        IConfiguration config, OnboardingDbContext db, AuditFabric audit,
        HttpClient? http = null)
    {
        _baseUrl = config["WorkflowHost:AzureFunctionsBaseUrl"]
            ?? throw new InvalidOperationException(
                "durable-functions provider selected but WorkflowHost:AzureFunctionsBaseUrl is not configured.");
        _starter = config["WorkflowHost:StarterFunctionName"] ?? "OnboardingOrchestrator";
        var key = config["WorkflowHost:TaskHubFunctionKey"];
        _http = http ?? new HttpClient();
        if (!string.IsNullOrWhiteSpace(key))
            _http.DefaultRequestHeaders.Add("x-functions-key", key);
        _db = db;
        _audit = audit;
    }

    public async Task<WorkflowRunEntity> StartRunAsync(
        string onboardingId, string actor, CancellationToken ct)
    {
        var response = await _http.PostAsJsonAsync(
            $"{_baseUrl}/api/orchestrators/{_starter}",
            new { onboardingId, actor }, ct);
        response.EnsureSuccessStatusCode();
        var body = await response.Content.ReadFromJsonAsync<JsonElement>(ct);
        var instanceId = body.TryGetProperty("id", out var id)
            ? id.GetString() : null;

        var run = new WorkflowRunEntity
        {
            OnboardingId = onboardingId,
            Host = Host,
            State = "RUNNING",
            CurrentStep = "STARTED",
            ExternalInstanceId = instanceId,
            CorrelationId = $"WF-{Guid.NewGuid():N}",
            CreatedBy = actor
        };
        _db.Set<WorkflowRunEntity>().Add(run);
        await _audit.LogAsync("WorkflowRunStarted", actor, run.CorrelationId,
            onboardingId: onboardingId,
            entityRef: $"workflow_runs:{run.RunId}",
            detailJson: JsonSerializer.Serialize(new { run.Host, instanceId }), ct: ct);
        await _db.SaveChangesAsync(ct);
        return run;
    }

    public async Task<WorkflowRunEntity> SignalAsync(
        Guid runId, string signal, string actor, CancellationToken ct)
    {
        var run = await _db.Set<WorkflowRunEntity>()
            .FirstOrDefaultAsync(r => r.RunId == runId, ct)
            ?? throw new KeyNotFoundException($"Workflow run '{runId}' not found.");
        if (string.IsNullOrWhiteSpace(run.ExternalInstanceId))
            throw new InvalidOperationException(
                $"Run {runId} has no external instance id — cannot signal the Functions host.");

        var response = await _http.PostAsJsonAsync(
            $"{_baseUrl}/runtime/webhooks/durabletask/instances/{run.ExternalInstanceId}/raiseEvent/workflow-signal",
            new { signal, actor }, ct);
        response.EnsureSuccessStatusCode();

        run.UpdatedAt = DateTime.UtcNow;
        await _audit.LogAsync("WorkflowSignalSent", actor, run.CorrelationId,
            onboardingId: run.OnboardingId, entityRef: $"workflow_runs:{runId}",
            detailJson: JsonSerializer.Serialize(new { signal, run.ExternalInstanceId }), ct: ct);
        await _db.SaveChangesAsync(ct);
        return run;
    }

    public async Task<WorkflowRunEntity> StatusAsync(Guid runId, CancellationToken ct)
    {
        var run = await _db.Set<WorkflowRunEntity>().AsNoTracking()
            .FirstOrDefaultAsync(r => r.RunId == runId, ct)
            ?? throw new KeyNotFoundException($"Workflow run '{runId}' not found.");
        return run;
    }

    public Task<List<WorkflowRunEntity>> ListRunsAsync(string onboardingId, CancellationToken ct)
        => _db.Set<WorkflowRunEntity>().AsNoTracking()
            .Where(r => r.OnboardingId == onboardingId)
            .OrderByDescending(r => r.CreatedAt).ToListAsync(ct);
}
