using KoreValues.Module.Services;
using Common.Fabric;
using Fabric.Data;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddCommonFabric(builder.Configuration);
builder.Services.AddFabricData(builder.Configuration);
builder.Services.AddGrpc();
builder.Services.AddScoped<ValuesService>();

var app = builder.Build();

app.MapGrpcService<ValuesService>();
app.MapGet("/", () => "KoreValues Module - Data & Logic Processing Service");
app.MapGet("/health", () => Results.Ok(new { status = "healthy", service = "KoreValues.Module" }));

app.Run();
