using Microsoft.AspNetCore.Components;
using Microsoft.AspNetCore.Components.Web;
using Microsoft.AspNetCore.Mvc;
using Sentinel.OmniView.Console.Models;
using Sentinel.OmniView.Console.Services;

var builder = WebApplication.CreateBuilder(args);
builder.Logging.AddJsonConsole(options =>
{
    options.IncludeScopes = true;
    options.TimestampFormat = "O";
    options.UseUtcTimestamp = true;
});

builder.Services.AddRazorPages();
builder.Services.AddServerSideBlazor();

builder.Services.AddSingleton<IKrptEventStore, SqlKrptEventStore>();
builder.Services.AddSingleton<IOmniViewJobStore, SqlOmniViewJobStore>();
builder.Services.AddSingleton<IKrptPublisherService, KrptPublisherService>();
builder.Services.AddSingleton<IPlaybookService, PlaybookService>();
builder.Services.AddHealthChecks();
builder.Services.AddSingleton<IInfrastructureErrorPublisher, ServiceBusInfrastructureErrorPublisher>();
builder.Services.AddSingleton<ISuperNodeCommandCenterService>(sp =>
{
    var configured = builder.Configuration["SuperNodes:SnapshotPath"];
    var path = string.IsNullOrWhiteSpace(configured)
        ? Path.Combine(builder.Environment.ContentRootPath, SuperNodeCommandCenterService.DefaultRelativePath)
        : configured;
    return new SuperNodeCommandCenterService(
        path,
        sp.GetRequiredService<ILogger<SuperNodeCommandCenterService>>(),
        sp.GetRequiredService<IInfrastructureErrorPublisher>());
});

builder.Services.AddHttpClient<OmniViewClient>(client =>
{
    var baseUrl = builder.Configuration["OmniView:BaseUrl"] ?? "https://omniview.korenet.cloud";
    client.BaseAddress = new Uri(baseUrl);
});

builder.Services.AddHttpClient<KrptEventsClient>(client =>
{
    var baseUrl = builder.Configuration["SentinelKrpt:BaseUrl"] ?? "https://sentinel-krpt.korenet.cloud";
    client.BaseAddress = new Uri(baseUrl);
    client.Timeout = TimeSpan.FromSeconds(10);
});

var app = builder.Build();

if (!app.Environment.IsDevelopment())
{
    app.UseExceptionHandler("/Error");
    app.UseHsts();
}

app.UseHttpsRedirection();
app.Use(async (context, next) =>
{
    context.Response.OnStarting(() =>
    {
        var headers = context.Response.Headers;
        headers["X-Content-Type-Options"] = "nosniff";
        headers["X-Frame-Options"] = "SAMEORIGIN";
        headers["X-XSS-Protection"] = "1; mode=block";
        headers["Referrer-Policy"] = "strict-origin-when-cross-origin";
        var ct = context.Response.ContentType;
        if (ct != null && ct.StartsWith("text/html", StringComparison.OrdinalIgnoreCase))
            headers["Cache-Control"] = "no-cache, no-store, must-revalidate";
        return Task.CompletedTask;
    });
    await next();
});
app.UseStaticFiles();
app.UseRouting();
app.MapHealthChecks("/health");
app.MapHealthChecks("/health/live");
app.MapHealthChecks("/health/ready");

var krptIngestKey = Environment.GetEnvironmentVariable("SENTINEL_KRPT_INGEST_KEY")
    ?? builder.Configuration["Sentinel:KrptIngestKey"];

var krptApi = app.MapGroup("/api/krpt");

krptApi.MapPost("/ingest", async (
    HttpContext context,
    IKrptEventStore store,
    [FromBody] KrptEvent evt,
    CancellationToken ct) =>
{
    if (!string.IsNullOrWhiteSpace(krptIngestKey))
    {
        var providedKey = context.Request.Headers["X-KRPT-INGEST-KEY"].FirstOrDefault();
        if (string.IsNullOrWhiteSpace(providedKey) || providedKey != krptIngestKey)
        {
            return Results.Unauthorized();
        }
    }

    if (string.IsNullOrWhiteSpace(evt.Name))
    {
        return Results.BadRequest(new { error = "Name is required" });
    }

    if (string.IsNullOrWhiteSpace(evt.Severity))
    {
        evt.Severity = "info";
    }

    if (evt.RaisedAtUtc == default)
    {
        evt.RaisedAtUtc = DateTime.UtcNow;
    }

    var stored = await store.AddAsync(evt, ct);
    return Results.Accepted(value: new { id = stored.Id, ingestedAtUtc = stored.IngestedAtUtc });
})
.WithName("IngestKrptEvent");

krptApi.MapGet("/recent", async (
    IKrptEventStore store,
    [FromQuery] int take = 100,
    CancellationToken ct = default) =>
{
    take = Math.Clamp(take, 1, 1000);
    var events = await store.GetRecentAsync(take, ct);
    return Results.Ok(events);
})
.WithName("GetRecentKrptEvents");

krptApi.MapGet("/count", async (
    IKrptEventStore store,
    CancellationToken ct = default) =>
{
    var count = await store.GetCountAsync(ct);
    return Results.Ok(new { count });
})
.WithName("GetKrptEventCount");

var omniviewApi = app.MapGroup("/api/omniview");

var omniviewApiKey = Environment.GetEnvironmentVariable("SENTINEL_OMNIVIEW_API_KEY")
    ?? builder.Configuration["Sentinel:OmniViewApiKey"];

var godModeRoles = new HashSet<string>(StringComparer.OrdinalIgnoreCase)
{
    "SentinelSupervisor",
    "SentinelAdmin",
    "SystemAdministrator",
    "ComplianceOfficer"
};

var superNodeApi = app.MapGroup("/api/supernodes");

superNodeApi.AddEndpointFilter(async (invocation, next) =>
{
    var context = invocation.HttpContext;
    var correlationId = SuperNodeCorrelation.Apply(context);
    if (!string.IsNullOrWhiteSpace(omniviewApiKey))
    {
        var providedKey = context.Request.Headers["X-OMNIVIEW-API-KEY"].FirstOrDefault();
        if (string.IsNullOrWhiteSpace(providedKey) || providedKey != omniviewApiKey)
        {
            return Results.Unauthorized();
        }
    }
    using var scope = app.Logger.BeginScope(new Dictionary<string, object> { ["correlationId"] = correlationId });
    return await next(invocation);
});

superNodeApi.MapGet("/command-center", (HttpContext context, ISuperNodeCommandCenterService centre) =>
{
    var correlationId = context.Response.Headers[SuperNodeCorrelation.Header].ToString();
    var result = centre.Load(correlationId);
    return result.Available
        ? Results.Ok(result.Snapshot)
        : Results.Json(new { status = "UNAVAILABLE", error = result.Error, correlationId }, statusCode: 503);
})
.WithName("GetSuperNodeCommandCenter");

superNodeApi.MapGet("/topology", (HttpContext context, ISuperNodeCommandCenterService centre) =>
{
    var correlationId = context.Response.Headers[SuperNodeCorrelation.Header].ToString();
    var result = centre.Load(correlationId);
    if (!result.Available)
    {
        return Results.Json(new { status = "UNAVAILABLE", error = result.Error, correlationId }, statusCode: 503);
    }
    return result.Snapshot!.OmegaTopology is null
        ? Results.Json(new { status = "UNAVAILABLE", error = "Snapshot does not contain korenet.omega-topology/v1", correlationId }, statusCode: 503)
        : Results.Ok(result.Snapshot.OmegaTopology);
})
.WithName("GetOmegaTopology");

superNodeApi.MapGet("/nodes/{nodeId}", (HttpContext context, ISuperNodeCommandCenterService centre, string nodeId) =>
{
    var correlationId = context.Response.Headers[SuperNodeCorrelation.Header].ToString();
    var result = centre.Load(correlationId);
    if (!result.Available)
    {
        return Results.Json(new { status = "UNAVAILABLE", error = result.Error, correlationId }, statusCode: 503);
    }
    var node = result.Snapshot!.Nodes.FirstOrDefault(n => string.Equals(n.Id, nodeId, StringComparison.OrdinalIgnoreCase));
    return node is null
        ? Results.NotFound(new { error = $"SuperNode {nodeId} is not in the registry", correlationId })
        : Results.Ok(node);
})
.WithName("GetSuperNode");

omniviewApi.MapPost("/trigger", async (
    HttpContext context,
    IOmniViewJobStore jobStore,
    IKrptPublisherService krptPublisher,
    [FromBody] OmniViewTriggerRequest request,
    CancellationToken ct) =>
{
    if (!string.IsNullOrWhiteSpace(omniviewApiKey))
    {
        var providedKey = context.Request.Headers["X-OMNIVIEW-API-KEY"].FirstOrDefault();
        if (string.IsNullOrWhiteSpace(providedKey) || providedKey != omniviewApiKey)
        {
            return Results.Unauthorized();
        }
    }

    var triggeredBy = context.Request.Headers["X-SENTINEL-USER"].FirstOrDefault() ?? "anonymous";
    var triggeredByRole = context.Request.Headers["X-SENTINEL-ROLE"].FirstOrDefault() ?? "SentinelOperator";

    if (request.Mode == OmniViewJobMode.GOD_MODE)
    {
        if (!godModeRoles.Contains(triggeredByRole))
        {
            return Results.Json(new OmniViewTriggerResponse
            {
                Success = false,
                Message = $"GOD_MODE requires one of these roles: {string.Join(", ", godModeRoles)}. Current role: {triggeredByRole}"
            }, statusCode: 403);
        }

        if (request.GodModeAuthorization == null ||
            string.IsNullOrWhiteSpace(request.GodModeAuthorization.AuthorizedBy) ||
            string.IsNullOrWhiteSpace(request.GodModeAuthorization.LickSignature) ||
            string.IsNullOrWhiteSpace(request.GodModeAuthorization.ConfirmationCode))
        {
            return Results.Json(new OmniViewTriggerResponse
            {
                Success = false,
                Message = "GOD_MODE requires complete authorization: AuthorizedBy, LickSignature, and ConfirmationCode"
            }, statusCode: 400);
        }
    }

    var job = await jobStore.CreateJobAsync(request, triggeredBy, triggeredByRole, ct);

    var published = await krptPublisher.PublishOmniViewTriggerAsync(job, request.GodModeAuthorization, ct);

    if (published)
    {
        await jobStore.UpdateJobStatusAsync(job.JobRunId, OmniViewJobStatus.Running, ct: ct);
    }

    return Results.Accepted(value: new OmniViewTriggerResponse
    {
        Success = true,
        JobRunId = job.JobRunId,
        KrptId = job.KrptId,
        Message = published
            ? $"OmniView {request.Mode} sweep triggered successfully"
            : $"OmniView {request.Mode} sweep queued (Service Bus unavailable)",
        TriggeredAt = job.CreatedAt
    });
})
.WithName("TriggerOmniViewSweep");

omniviewApi.MapGet("/jobs", async (
    IOmniViewJobStore jobStore,
    [FromQuery] int take = 100,
    [FromQuery] string? status = null,
    CancellationToken ct = default) =>
{
    take = Math.Clamp(take, 1, 1000);
    OmniViewJobStatus? statusFilter = null;

    if (!string.IsNullOrWhiteSpace(status) && Enum.TryParse<OmniViewJobStatus>(status, true, out var parsed))
    {
        statusFilter = parsed;
    }

    var jobs = await jobStore.GetJobsAsync(take, statusFilter, ct);
    return Results.Ok(jobs);
})
.WithName("GetOmniViewJobs");

omniviewApi.MapGet("/jobs/{jobRunId}", async (
    IOmniViewJobStore jobStore,
    string jobRunId,
    CancellationToken ct = default) =>
{
    var job = await jobStore.GetJobAsync(jobRunId, ct);
    if (job == null)
    {
        return Results.NotFound(new { error = $"Job {jobRunId} not found" });
    }
    return Results.Ok(job);
})
.WithName("GetOmniViewJob");

omniviewApi.MapGet("/jobs/count", async (
    IOmniViewJobStore jobStore,
    [FromQuery] string? status = null,
    CancellationToken ct = default) =>
{
    OmniViewJobStatus? statusFilter = null;

    if (!string.IsNullOrWhiteSpace(status) && Enum.TryParse<OmniViewJobStatus>(status, true, out var parsed))
    {
        statusFilter = parsed;
    }

    var count = await jobStore.GetJobCountAsync(statusFilter, ct);
    return Results.Ok(new { count });
})
.WithName("GetOmniViewJobCount");

omniviewApi.MapPost("/jobs/{jobRunId}/complete", async (
    HttpContext context,
    IOmniViewJobStore jobStore,
    string jobRunId,
    [FromBody] OmniViewJobSummary? summary,
    CancellationToken ct = default) =>
{
    if (!string.IsNullOrWhiteSpace(omniviewApiKey))
    {
        var providedKey = context.Request.Headers["X-OMNIVIEW-API-KEY"].FirstOrDefault();
        if (string.IsNullOrWhiteSpace(providedKey) || providedKey != omniviewApiKey)
        {
            return Results.Unauthorized();
        }
    }

    try
    {
        var job = await jobStore.UpdateJobStatusAsync(jobRunId, OmniViewJobStatus.Completed, summary, ct: ct);
        return Results.Ok(job);
    }
    catch (KeyNotFoundException)
    {
        return Results.NotFound(new { error = $"Job {jobRunId} not found" });
    }
})
.WithName("CompleteOmniViewJob");

omniviewApi.MapPost("/jobs/{jobRunId}/fail", async (
    HttpContext context,
    IOmniViewJobStore jobStore,
    string jobRunId,
    [FromBody] string? errorMessage,
    CancellationToken ct = default) =>
{
    if (!string.IsNullOrWhiteSpace(omniviewApiKey))
    {
        var providedKey = context.Request.Headers["X-OMNIVIEW-API-KEY"].FirstOrDefault();
        if (string.IsNullOrWhiteSpace(providedKey) || providedKey != omniviewApiKey)
        {
            return Results.Unauthorized();
        }
    }

    try
    {
        var job = await jobStore.UpdateJobStatusAsync(jobRunId, OmniViewJobStatus.Failed, errorMessage: errorMessage, ct: ct);
        return Results.Ok(job);
    }
    catch (KeyNotFoundException)
    {
        return Results.NotFound(new { error = $"Job {jobRunId} not found" });
    }
})
.WithName("FailOmniViewJob");

omniviewApi.MapGet("/playbooks", async (
    IPlaybookService playbookService,
    [FromQuery] string? category = null,
    CancellationToken ct = default) =>
{
    var playbooks = await playbookService.GetPlaybooksAsync(ct);

    if (!string.IsNullOrWhiteSpace(category))
    {
        playbooks = playbooks.Where(p => p.Category.Equals(category, StringComparison.OrdinalIgnoreCase)).ToList();
    }

    return Results.Ok(new
    {
        count = playbooks.Count,
        playbooks = playbooks.Select(p => new
        {
            p.Id,
            p.Name,
            p.Category,
            p.Description,
            p.Profile,
            p.RoleMinimum,
            p.ConfirmationRequired,
            p.ConfirmationPhrase,
            p.EnvironmentRestrictions,
            ui = p.Ui
        })
    });
})
.WithName("GetPlaybooks");

omniviewApi.MapGet("/playbooks/{playbookId}", async (
    IPlaybookService playbookService,
    string playbookId,
    CancellationToken ct = default) =>
{
    var playbook = await playbookService.GetPlaybookAsync(playbookId, ct);
    if (playbook == null)
    {
        return Results.NotFound(new { error = $"Playbook {playbookId} not found" });
    }
    return Results.Ok(playbook);
})
.WithName("GetPlaybook");

omniviewApi.MapGet("/ui-actions", async (
    IPlaybookService playbookService,
    CancellationToken ct = default) =>
{
    var uiActions = await playbookService.GetUiActionsAsync(ct);
    return Results.Ok(uiActions);
})
.WithName("GetUiActions");

omniviewApi.MapPost("/run-playbook/{playbookId}", async (
    HttpContext context,
    IPlaybookService playbookService,
    IOmniViewJobStore jobStore,
    IKrptPublisherService krptPublisher,
    string playbookId,
    [FromBody] RunPlaybookRequest? request,
    CancellationToken ct) =>
{
    if (!string.IsNullOrWhiteSpace(omniviewApiKey))
    {
        var providedKey = context.Request.Headers["X-OMNIVIEW-API-KEY"].FirstOrDefault();
        if (string.IsNullOrWhiteSpace(providedKey) || providedKey != omniviewApiKey)
        {
            return Results.Unauthorized();
        }
    }

    var playbook = await playbookService.GetPlaybookAsync(playbookId, ct);
    if (playbook == null)
    {
        return Results.NotFound(new RunPlaybookResponse
        {
            Success = false,
            Message = $"Playbook {playbookId} not found"
        });
    }

    var triggeredBy = context.Request.Headers["X-SENTINEL-USER"].FirstOrDefault() ?? "anonymous";
    var triggeredByRole = context.Request.Headers["X-SENTINEL-ROLE"].FirstOrDefault() ?? "SentinelOperator";

    var roleHierarchy = new Dictionary<string, int>(StringComparer.OrdinalIgnoreCase)
    {
        { "SentinelOperator", 1 },
        { "SentinelSupervisor", 2 },
        { "SentinelAdmin", 3 },
        { "SystemAdministrator", 4 },
        { "ComplianceOfficer", 3 }
    };

    var requiredRoleLevel = roleHierarchy.GetValueOrDefault(playbook.RoleMinimum, 1);
    var userRoleLevel = roleHierarchy.GetValueOrDefault(triggeredByRole, 1);

    if (userRoleLevel < requiredRoleLevel)
    {
        return Results.Json(new RunPlaybookResponse
        {
            Success = false,
            PlaybookId = playbookId,
            PlaybookName = playbook.Name,
            Message = $"Playbook '{playbook.Name}' requires role {playbook.RoleMinimum} or higher. Current role: {triggeredByRole}"
        }, statusCode: 403);
    }

    if (playbook.ConfirmationRequired && !string.IsNullOrWhiteSpace(playbook.ConfirmationPhrase))
    {
        if (string.IsNullOrWhiteSpace(request?.ConfirmationPhrase) ||
            !request.ConfirmationPhrase.Equals(playbook.ConfirmationPhrase, StringComparison.Ordinal))
        {
            return Results.Json(new RunPlaybookResponse
            {
                Success = false,
                PlaybookId = playbookId,
                PlaybookName = playbook.Name,
                Message = $"Playbook '{playbook.Name}' requires confirmation phrase: '{playbook.ConfirmationPhrase}'"
            }, statusCode: 400);
        }
    }

    var triggerRequest = await playbookService.BuildTriggerRequestFromPlaybookAsync(playbook, request?.Overrides, ct);

    if (playbook.Profile.Equals("GOD_MODE", StringComparison.OrdinalIgnoreCase))
    {
        if (request?.GodModeAuthorization == null ||
            string.IsNullOrWhiteSpace(request.GodModeAuthorization.AuthorizedBy) ||
            string.IsNullOrWhiteSpace(request.GodModeAuthorization.LickSignature) ||
            string.IsNullOrWhiteSpace(request.GodModeAuthorization.ConfirmationCode))
        {
            return Results.Json(new RunPlaybookResponse
            {
                Success = false,
                PlaybookId = playbookId,
                PlaybookName = playbook.Name,
                Message = "GOD_MODE playbook requires complete authorization: AuthorizedBy, LickSignature, and ConfirmationCode"
            }, statusCode: 400);
        }

        triggerRequest.GodModeAuthorization = new GodModeAuthorizationRequest
        {
            AuthorizedBy = request.GodModeAuthorization.AuthorizedBy,
            AuthorizationReason = request.GodModeAuthorization.AuthorizationReason ?? $"Playbook execution: {playbook.Name}",
            LickSignature = request.GodModeAuthorization.LickSignature,
            ConfirmationCode = request.GodModeAuthorization.ConfirmationCode
        };
    }

    var job = await jobStore.CreateJobAsync(triggerRequest, triggeredBy, triggeredByRole, ct);

    var published = await krptPublisher.PublishOmniViewTriggerAsync(job, triggerRequest.GodModeAuthorization, ct);

    if (published)
    {
        await jobStore.UpdateJobStatusAsync(job.JobRunId, OmniViewJobStatus.Running, ct: ct);
    }

    return Results.Accepted(value: new RunPlaybookResponse
    {
        Success = true,
        PlaybookId = playbookId,
        PlaybookName = playbook.Name,
        JobRunId = job.JobRunId,
        KrptId = job.KrptId,
        Message = published
            ? $"Playbook '{playbook.Name}' executed successfully"
            : $"Playbook '{playbook.Name}' queued (Service Bus unavailable)",
        TriggeredAt = job.CreatedAt,
        KrptPayload = new
        {
            playbook.KrptTemplate.KrptType,
            triggerRequest.Mode,
            triggerRequest.DateFrom,
            triggerRequest.DateTo,
            triggerRequest.DryRun,
            triggerRequest.EnforceVisibility,
            triggerRequest.BankFilter,
            triggerRequest.RegionFilter,
            triggerRequest.CurrencyFilter
        }
    });
})
.WithName("RunPlaybook");

app.MapBlazorHub();
app.MapFallbackToPage("/_Host");

app.Run();
