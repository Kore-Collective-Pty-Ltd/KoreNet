using Common.Fabric.Messaging;
using Microsoft.AspNetCore.Builder;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Common.Fabric;
using KoreChain.Validators.Services;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddControllers();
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


builder.Services.AddCommonFabric(builder.Configuration);

// The validation-layer stack (syntax/semantic/cryptographic/economic/consensus),
// KoreConsensusMechanism and every per-chain validator. Previously never called, so
// only the two Bitcoin services below were resolvable and the rest were dead weight.
builder.Services.AddKoreValidators();

builder.Services.AddScoped<IBitcoinCoreValidatorService, BitcoinCoreValidatorService>();
builder.Services.AddScoped<IBitcoinNodeService, BitcoinNodeService>();


builder.Services.AddCors(options =>
{
    options.AddPolicy("AllowAll", policy =>
    {
        policy.AllowAnyOrigin()
              .AllowAnyMethod()
              .AllowAnyHeader();
    });
});

builder.Services.AddHealthChecks();

// Fail fast at container-build time if AddCommonFabric's canonical
// IMessageBus or IKoreEventHubPublisher registrations have been shadowed
// by a later AddSingleton/AddScoped, or if a pre-AddCommonFabric
// IMessageBus pre-registration silently no-op'd the EventHub mirroring
// decorator (the class of bug fixed in PR #4431/#4462/#4466). Runs once
// at startup - zero cost in the hot path.
// KoreID-enforcement rollout Stage 1 - Warn (non-breaking): logs any publish lacking a
// KoreID or sender/predecessor KoreID but still emits. Guarantees every event-bus message
// carries its own KoreID + the sender's KoreID (lineage predecessor). Advance to Enforce
// per docs/runbooks/koreid-enforcement-rollout.md once coverage is 100%.
builder.Services.AddKoreIdEnforcement(Common.Fabric.Messaging.KoreIdEnforcementMode.Warn, requirePredecessor: true);
builder.Services.ValidateCommonFabricMessaging();

var app = builder.Build();

if (app.Environment.IsDevelopment() || app.Environment.IsProduction())
{
    app.UseSwagger();
    app.UseSwaggerUI();
}

app.UseCors("AllowAll");

app.UseAuthorization();

app.MapControllers();

app.MapHealthChecks("/health");
app.MapHealthChecks("/healthz");

// Reports how much of the validator fleet is actually resolvable, so a registration
// regression shows up as a number rather than as a chain quietly being unavailable.
app.MapGet("/readyz", (IServiceProvider sp) =>
{
    var discovered = KoreChain.Validators.Services.ValidatorFactory.DiscoverChainValidatorServices();
    var unresolvable = discovered
        .Where(pair => sp.GetService(pair.Contract) is null)
        .Select(pair => pair.Contract.Name)
        .ToArray();

    var payload = new
    {
        status = unresolvable.Length == 0 ? "ready" : "degraded",
        service = "korechain-validators",
        chainValidators = discovered.Length,
        unresolvable,
        evidence_basis = "DI container resolution of every discovered chain validator contract; no chain connectivity is implied"
    };

    return unresolvable.Length == 0
        ? Results.Ok(payload)
        : Results.Json(payload, statusCode: StatusCodes.Status503ServiceUnavailable);
});

app.Run();
