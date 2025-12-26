using Microsoft.AspNetCore.Components;
using Microsoft.AspNetCore.Components.Web;
using Microsoft.AspNetCore.Mvc;
using Sentinel.OmniView.Console.Models;
using Sentinel.OmniView.Console.Services;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddRazorPages();
builder.Services.AddServerSideBlazor();

builder.Services.AddSingleton<IKrptEventStore, PostgresKrptEventStore>();
builder.Services.AddSingleton<IOmniViewJobStore, PostgresOmniViewJobStore>();
builder.Services.AddSingleton<IKrptPublisherService, KrptPublisherService>();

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
app.UseStaticFiles();
app.UseRouting();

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

app.MapBlazorHub();
app.MapFallbackToPage("/_Host");

app.Run();
