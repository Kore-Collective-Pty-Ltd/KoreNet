using System.Threading.RateLimiting;

var builder = WebApplication.CreateBuilder(args);
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen(c =>
{
// Include XML documentation comments for Swagger
    var xmlFile = $"{System.Reflection.Assembly.GetExecutingAssembly().GetName().Name}.xml";
    var xmlPath = Path.Combine(AppContext.BaseDirectory, xmlFile);
    if (File.Exists(xmlPath))
    {
        c.IncludeXmlComments(xmlPath, includeControllerXmlComments: true);
    }
});

builder.Services.AddHealthChecks();
builder.Services.AddRateLimiter(opts =>
{
    opts.GlobalLimiter = PartitionedRateLimiter.Create<HttpContext, string>(ctx =>
        RateLimitPartition.GetFixedWindowLimiter(
            ctx.Connection.RemoteIpAddress?.ToString() ?? "unknown",
            _ => new FixedWindowRateLimiterOptions
            {
                PermitLimit = 60, Window = TimeSpan.FromMinutes(1),
                QueueProcessingOrder = QueueProcessingOrder.OldestFirst, QueueLimit = 10
            }));
});

var app = builder.Build();
if (app.Environment.IsDevelopment()) { app.UseSwagger(); app.UseSwaggerUI(); }
app.UseRateLimiter();
app.MapHealthChecks("/health");
app.MapHealthChecks("/healthz");

app.MapGet("/verify/{requestId}", (string requestId) =>
{
    // No PII leakage - only return verification status
    return Results.Ok(new
    {
        RequestId = requestId,
        LickVerification = "Pending",
        MerkleProofStatus = "NotYetAnchored",
        UVTimeline = Array.Empty<object>(),
        Timestamp = DateTimeOffset.UtcNow
    });
}).WithName("Verify").WithOpenApi();

app.MapGet("/", () => new { Service = "VerificationPortal", Version = "1.0.0" });
app.Run("http://+:80");
