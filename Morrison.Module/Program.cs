using Microsoft.AspNetCore.Builder;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Common.Fabric;

var builder = WebApplication.CreateBuilder(args);

// Add services
builder.Services.AddGrpc();
builder.Services.AddCommonFabricServices();
builder.Services.AddHealthChecks();

var app = builder.Build();

// Configure HTTP request pipeline
app.MapGrpcService<Morrison.Module.Services.MorrisonService>();
app.MapHealthChecks("/health");
app.MapGet("/", () => "Morrison Module - Military Grade Orchestration");

app.Run();
