using KoreMessages.Core.Pipeline;
using KoreMessages.Core.SchemaRegistry;
using KoreMessages.Api.Services;
using Microsoft.AspNetCore.Authentication.JwtBearer;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;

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
builder.Services.AddSingleton<IngestPipeline>();
builder.Services.AddAuthentication(JwtBearerDefaults.AuthenticationScheme).AddJwtBearer(options =>
{
    options.Authority = "https://auth.korenet.cloud";
    options.Audience = "korenet-fleet";
    options.RequireHttpsMetadata = true;
});
builder.Services.AddAuthorization();
builder.Services.AddSingleton<IMessageReplayStore>(services =>
{
    var environment = services.GetRequiredService<IHostEnvironment>();
    return environment.IsDevelopment() || environment.IsEnvironment("Test")
        ? new DevelopmentMessageReplayStore()
        : AzureTableMessageReplayStore.FromConfiguration(services.GetRequiredService<IConfiguration>());
});

var app = builder.Build();
await app.Services.GetRequiredService<IMessageReplayStore>().AssertReadyAsync();
if (app.Environment.IsDevelopment()) { app.UseSwagger(); app.UseSwaggerUI(); }
app.UseAuthentication();
app.UseAuthorization();
app.MapHealthChecks("/health");

app.MapPost("/ingest/signed", async (IngestRequest req, IngestPipeline pipeline, IMessageReplayStore replayStore,
    IConfiguration configuration, CancellationToken cancellationToken) =>
{
    try
    {
        ValidateMetadata(req);
        var canonical = pipeline.CanonicalizePayload(req.Payload);
        var signedEnvelope = JsonSerializer.Serialize(new
        {
            CanonicalPayload = canonical,
            req.SchemaType,
            req.CorrelationId,
            req.CausationId,
            req.IdempotencyKey,
            req.SigningKeyId
        });
        var publicKeyPem = configuration[$"KoreMessages:SigningPublicKeys:{req.SigningKeyId}"];
        if (string.IsNullOrWhiteSpace(publicKeyPem) || !VerifySignature(signedEnvelope, req.SignatureBase64, publicKeyPem))
            return Results.Unauthorized();
        var envelope = pipeline.Process(req.Payload, req.SchemaType, req.CorrelationId);
        var replay = await replayStore.AcceptAsync(
            req.IdempotencyKey, envelope.CanonicalHash, envelope.EnvelopeId, cancellationToken);
        if (replay.Conflict)
            return Results.Conflict(new { Error = "Idempotency key reused with different payload" });
        return Results.Ok(replay.ExistingEnvelopeId is null
            ? envelope
            : envelope with { EnvelopeId = replay.ExistingEnvelopeId });
    }
    catch (Exception ex)
    {
        return Results.BadRequest(new { Error = ex.Message });
    }
}).RequireAuthorization();

app.MapGet("/schemas", () => Results.Ok(KnownSchemas.All)).RequireAuthorization();
app.MapGet("/schemas/{schemaType}", (string schemaType) =>
    KnownSchemas.All.TryGetValue(schemaType, out var schema) ? Results.Ok(schema) : Results.NotFound()).RequireAuthorization();

app.MapGet("/", () => new { Service = "KoreMessages", Version = "1.0.0" });
app.Run();

static void ValidateMetadata(IngestRequest request)
{
    if (string.IsNullOrWhiteSpace(request.CorrelationId) || string.IsNullOrWhiteSpace(request.CausationId) ||
        string.IsNullOrWhiteSpace(request.IdempotencyKey) || string.IsNullOrWhiteSpace(request.SigningKeyId) ||
        string.IsNullOrWhiteSpace(request.SignatureBase64))
        throw new ArgumentException("Correlation, causation, idempotency and signature metadata are required");
}

static bool VerifySignature(string canonicalPayload, string signatureBase64, string publicKeyPem)
{
    try
    {
        using var rsa = RSA.Create();
        rsa.ImportFromPem(publicKeyPem);
        return rsa.VerifyData(Encoding.UTF8.GetBytes(canonicalPayload), Convert.FromBase64String(signatureBase64),
            HashAlgorithmName.SHA256, RSASignaturePadding.Pkcs1);
    }
    catch (Exception)
    {
        return false;
    }
}

record IngestRequest(string Payload, string SchemaType, string CorrelationId, string CausationId,
    string IdempotencyKey, string SigningKeyId, string SignatureBase64);
