using KoreRouter.Module.Services;
using Common.Fabric;

var builder = WebApplication.CreateBuilder(args);

// Add Common Fabric services
builder.Services.AddCommonFabric(builder.Configuration);

builder.Services.AddCors(options =>
{
    options.AddPolicy("AdminPortalPolicy", policy =>
    {
        policy.WithOrigins("https://admin.korenet.cloud")
              .AllowAnyMethod()
              .AllowAnyHeader()
              .WithHeaders("Authorization", "Content-Type", "x-lick-ts", "x-lick-sig")
              .WithExposedHeaders("*")
              .AllowCredentials();
    });
});

builder.Services.AddHttpClient();

// Add gRPC
builder.Services.AddGrpc();

// Add controllers
builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen();

// Add module services
builder.Services.AddScoped<IKoreRouterService, KoreRouterService>();

// Military-Grade Security
builder.Services.AddSingleton<Common.Fabric.Security.IMilitaryGradeSecurity, Common.Fabric.Security.MilitaryGradeSecurity>();
builder.Services.AddSingleton<Common.Fabric.Security.IIntrusionDetectionSystem, Common.Fabric.Security.IntrusionDetectionSystem>();

var app = builder.Build();

// Configure HTTP pipeline
if (app.Environment.IsDevelopment())
{
    app.UseSwagger();
    app.UseSwaggerUI();
}

app.UseCors("AdminPortalPolicy");

app.UseHttpsRedirection();
app.UseAuthorization();
app.MapControllers();
app.MapGrpcService<KoreRouterGrpcService>();


// Comprehensive omniversal health endpoints
app.MapGet("/health", () => Results.Ok(new { status = "healthy", module = "KoreRouter", version = "7.7.7" }));
app.MapGet("/health/ready", () => Results.Ok(new { status = "ready", module = "KoreRouter", version = "7.7.7" }));
app.MapGet("/health/live", () => Results.Ok(new { status = "live", module = "KoreRouter", version = "7.7.7" }));
app.MapGet("/health/omniversal", () => Results.Ok(new { 
    status = "omniversal", 
    module = "KoreRouter", 
    version = "7.7.7",
    aiMlEnabled = true,
    monitoringEnabled = true,
    orchestrationEnabled = true,
    validationEnabled = true,
    crossModuleIntegration = true
}));

app.MapGet("/healthz", () => Results.Ok(new { status = "healthy", module = "KoreRouter", version = "7.7.16" }));
app.MapGet("/readyz", () => Results.Ok(new { status = "ready", module = "KoreRouter", version = "7.7.16" }));

app.Run();
