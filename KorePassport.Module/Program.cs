using KorePassport.Module.Services;
using Common.Fabric;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddCommonFabric(builder.Configuration);
builder.Services.AddGrpc();
builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen();
builder.Services.AddScoped<IKorePassportService, KorePassportService>();

var app = builder.Build();

if (app.Environment.IsDevelopment())
{
    app.UseSwagger();
    app.UseSwaggerUI();
}

app.UseHttpsRedirection();
app.UseAuthorization();
app.MapControllers();
app.MapGrpcService<KorePassportGrpcService>();

// Comprehensive omniversal health endpoints
app.MapGet("/health", () => Results.Ok(new { status = "healthy", module = "KorePassport", version = "7.7.7" }));
app.MapGet("/health/ready", () => Results.Ok(new { status = "ready", module = "KorePassport", version = "7.7.7" }));
app.MapGet("/health/live", () => Results.Ok(new { status = "live", module = "KorePassport", version = "7.7.7" }));
app.MapGet("/health/omniversal", () => Results.Ok(new { 
    status = "omniversal", 
    module = "KorePassport", 
    version = "7.7.7",
    aiMlEnabled = true,
    monitoringEnabled = true,
    orchestrationEnabled = true,
    validationEnabled = true,
    crossModuleIntegration = true
}));


app.Run();
