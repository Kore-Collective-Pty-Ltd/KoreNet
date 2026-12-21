using UmbrellaApi;

if (args.SequenceEqual(new[] { "--healthcheck" }))
{
    using var handler = new HttpClientHandler { AllowAutoRedirect = false, UseProxy = false };
    using var client = new HttpClient(handler) { Timeout = TimeSpan.FromSeconds(5) };
    try
    {
        using var response = await client.GetAsync("http://127.0.0.1:8080/health/live");
        Environment.ExitCode = response.IsSuccessStatusCode ? 0 : 1;
    }
    catch (Exception error) when (error is HttpRequestException or TaskCanceledException) { Environment.ExitCode = 1; }
    return;
}

var builder = WebApplication.CreateBuilder(args);
builder.Logging.AddJsonConsole();
builder.Services.AddHealthChecks();
builder.Services.AddSingleton<IFailureAudit>(provider => new FailureAudit(
    provider.GetRequiredService<IConfiguration>(), provider.GetRequiredService<ILogger<FailureAudit>>()));
builder.Services.AddHttpClient<ReadBackend>().ConfigurePrimaryHttpMessageHandler(() =>
    new HttpClientHandler { AllowAutoRedirect = false, UseCookies = false, UseProxy = false });
var app = builder.Build();
app.MapHealthChecks("/health/live");
app.MapGet("/api/approvals", (HttpContext context, ReadBackend backend) => backend.ApprovalQueue(context));
app.MapGet("/api/evidence/jobs/{jobId}", (HttpContext context, ReadBackend backend, string jobId) => backend.EvidenceJob(context, jobId));
app.MapGet("/api/evidence", (HttpContext context) => ReadBackend.Failure(context, 503, "EVIDENCE_INDEX_NOT_IMPLEMENTED"));
app.MapGet("/health/ready", (HttpContext context) => ReadBackend.Failure(context, 503, "EVIDENCE_INDEX_NOT_IMPLEMENTED"));
app.MapGet("/", (HttpContext context) => ReadBackend.Failure(context, 503, "PARTIAL_IMPLEMENTATION"));
app.Run();