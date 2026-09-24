using LICK.KoreNet.Core.Interfaces;
using LICK.KoreNet.Core.Services;
using LICK.KoreNet.Infrastructure.KeyVault;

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

// LICK services
builder.Services.Configure<AzureKeyVaultOptions>(builder.Configuration.GetSection("KeyVault"));
builder.Services.AddSingleton<IKeyVaultProvider, AzureKeyVaultProvider>();
builder.Services.AddSingleton<ILickSigningService, LickSigningService>();

var app = builder.Build();

if (app.Environment.IsDevelopment())
{
    app.UseSwagger();
    app.UseSwaggerUI();
}

app.MapHealthChecks("/health");

app.MapPost("/sign", async (LICK.KoreNet.Core.Models.SignRequest request, ILickSigningService svc, CancellationToken ct) =>
{
    var result = await svc.SignAsync(request, ct);
    return Results.Ok(result);
}).WithName("Sign").WithOpenApi();

app.MapPost("/verify", async (LICK.KoreNet.Core.Models.VerifyRequest request, ILickSigningService svc, CancellationToken ct) =>
{
    var result = await svc.VerifyAsync(request, ct);
    return Results.Ok(result);
}).WithName("Verify").WithOpenApi();

app.MapPost("/key/rotate", async (LICK.KoreNet.Core.Models.KeyRotateRequest request, ILickSigningService svc, CancellationToken ct) =>
{
    var result = await svc.RotateKeyAsync(request, ct);
    return Results.Ok(result);
}).WithName("RotateKey").WithOpenApi();

app.MapGet("/", () => new { Service = "LICK.KoreNet", Version = "1.0.0", Status = "Running" });

app.Run();
