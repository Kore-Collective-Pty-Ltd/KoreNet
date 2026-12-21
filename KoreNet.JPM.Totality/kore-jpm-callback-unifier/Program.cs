using Microsoft.AspNetCore.Authentication.JwtBearer;
using Microsoft.IdentityModel.Tokens;
using Microsoft.OpenApi;
using System.Text;
using KoreNet.JPM.CallbackUnifier.Endpoints;
using KoreNet.JPM.CallbackUnifier.Services;
using StackExchange.Redis;
using KoreNet.Common.Persistence;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen(c =>
{
    c.SwaggerDoc("v1", new OpenApiInfo
    {
        Title = "KoreNet JPM Callback Unifier",
        Version = "7.7.7",
        Description = "JPMorgan Chase Callback Unifier - Unified webhook and callback management for payment notifications",
        Contact = new OpenApiContact
        {
            Name = "Kore Collective",
            Email = "sovereign@korenet.cloud"
        }
    });

    // Include XML documentation comments for Swagger
    var xmlFile = $"{System.Reflection.Assembly.GetExecutingAssembly().GetName().Name}.xml";
    var xmlPath = Path.Combine(AppContext.BaseDirectory, xmlFile);
    if (File.Exists(xmlPath))
    {
        c.IncludeXmlComments(xmlPath, includeControllerXmlComments: true);
    }
});

builder.Services.AddGrpc();
builder.Services.AddGrpcReflection();

var jwtSecret = builder.Configuration["JWT:Secret"]
    ?? Environment.GetEnvironmentVariable("KORENET_JWT_SECRET")
    ?? throw new InvalidOperationException(
        "JWT:Secret (or KORENET_JWT_SECRET) must be supplied from Key Vault. "
        + "This service authenticates JPMorgan payment callbacks; a default signing key "
        + "would let anyone mint a valid token.");
// a short key still validates tokens, so reject it here rather than at first forged request
if (Encoding.UTF8.GetByteCount(jwtSecret) < 32)
    throw new InvalidOperationException(
        "JWT:Secret must be at least 32 bytes for HMAC-SHA256 signing.");

builder.Services.AddAuthentication(JwtBearerDefaults.AuthenticationScheme)
    .AddJwtBearer(options =>
    {
        options.TokenValidationParameters = new TokenValidationParameters
        {
            ValidateIssuer = true,
            ValidateAudience = true,
            ValidateLifetime = true,
            ValidateIssuerSigningKey = true,
            ValidIssuer = builder.Configuration["JWT:Issuer"] ?? "korenet-jpm-callback",
            ValidAudience = builder.Configuration["JWT:Audience"] ?? "korenet-jpm-services",
            IssuerSigningKey = new SymmetricSecurityKey(Encoding.UTF8.GetBytes(jwtSecret))
        };
    });

var redisConnection = builder.Configuration["Redis:ConnectionString"]
    ?? builder.Configuration.GetConnectionString("Redis")
    ?? throw new InvalidOperationException(
        "Redis:ConnectionString must be set to Azure Cache for Redis (*.redis.cache.windows.net).");
if (!redisConnection.Contains(".redis.cache.windows.net", StringComparison.OrdinalIgnoreCase))
    throw new InvalidOperationException("In-cluster Redis endpoints are forbidden; use Azure Cache for Redis.");
builder.Services.AddSingleton<IConnectionMultiplexer>(sp =>
    ConnectionMultiplexer.Connect(redisConnection));

builder.Services.AddSingleton<ICallbackUnifierService, CallbackUnifierService>();
builder.Services.AddSingleton<IWebhookService, WebhookService>();
builder.Services.AddSingleton<INotificationService, NotificationService>();

// Counterparty callback signature verification (HMAC-SHA256 over the verbatim body).
// The secret is Key Vault-sourced via Callbacks__SigningSecret (or CALLBACK_SIGNING_SECRET).
// Deliberately NOT required at startup: an absent secret yields SignatureVerdict.SecretUnavailable
// and the ingress fails closed with 503 rather than crash-looping or accept-and-drop.
// A present-but-short secret is rejected by the verifier constructor.
builder.Services.AddSingleton<ICallbackSignatureVerifier>(_ =>
    new HmacCallbackSignatureVerifier(
        builder.Configuration["Callbacks:SigningSecret"]
        ?? Environment.GetEnvironmentVariable("CALLBACK_SIGNING_SECRET")));

builder.Services.AddSingleton<ICallbackRouterService, CallbackRouterService>();
builder.Services.AddSingleton<IRetryService, RetryService>();

// Durable callback archive — Azure SQL (dbo.jpm_callback_archive). The estate's
// system of record is SQL Server; every *ConnectionStrings* secret now resolves
// to korenet-sql-san-prod. Fail closed: the service must not start half-durable.
var archiveCs = builder.Configuration.GetConnectionString("FabricSqlDb")
    ?? builder.Configuration.GetConnectionString("FabricDb")
    ?? builder.Configuration.GetConnectionString("DefaultConnection")
    ?? Environment.GetEnvironmentVariable("KORENET_SQL_CONNECTION_STRING")
    ?? Environment.GetEnvironmentVariable("DATABASE_CONNECTION_STRING")
    ?? Environment.GetEnvironmentVariable("DB_CONNECTION_STRING")
    ?? throw new InvalidOperationException(
        "Callback archive requires a SQL Server connection string " +
        "(ConnectionStrings:FabricSqlDb/FabricDb/DefaultConnection or KORENET_SQL_CONNECTION_STRING).");
builder.Services.AddSingleton<KoreNet.JPM.CallbackUnifier.Services.ICallbackArchive>(sp =>
    new KoreNet.JPM.CallbackUnifier.Services.SqlCallbackArchive(
        sp.GetRequiredService<ILogger<KoreNet.JPM.CallbackUnifier.Services.SqlCallbackArchive>>(),
        archiveCs));

builder.Services.AddHealthChecks();

var app = builder.Build();

using (var archiveScope = app.Services.CreateScope())
{
    await archiveScope.ServiceProvider
        .GetRequiredService<KoreNet.JPM.CallbackUnifier.Services.ICallbackArchive>()
        .InitializeAsync();
}

app.UseSwagger();
app.UseSwaggerUI();

app.UseHttpsRedirection();
app.UseAuthentication();
app.UseAuthorization();

app.MapControllers();
app.MapCallbackIngress();
app.MapGrpcService<CallbackUnifierGrpcService>();
app.MapGrpcReflectionService();
app.MapHealthChecks("/health");

app.MapGet("/", () => Results.Json(new
{
    service = "KoreNet JPM Callback Unifier",
    version = "7.7.7",
    features = new[]
    {
        "Unified Webhook Management",
        "Multi-Channel Callback Routing",
        "Payment Status Notifications",
        "SWIFT gpi Tracker Integration",
        "Real-time Event Broadcasting",
        "Retry and Dead Letter Queue Management",
        "Callback Signature Verification",
        "Rate Limiting and Throttling"
    },
    status = "operational"
}));

app.Run();
