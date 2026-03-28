using KoreReconcile.Services;
using KoreReconcile.Services.Grpc;
using Microsoft.AspNetCore.Builder;
using Microsoft.AspNetCore.Hosting;
using Microsoft.AspNetCore.Server.Kestrel.Core;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;

var builder = WebApplication.CreateBuilder(args);

// Add services
builder.Services.AddGrpc();
builder.Services.AddGrpcReflection();
builder.Services.AddKoreReconcileServices(builder.Configuration);
builder.Services.AddHealthChecks();

// Configure Kestrel for HTTP/2 (gRPC)
builder.WebHost.ConfigureKestrel(options =>
{
    options.ListenAnyIP(8080); // HTTP for health checks
    options.ListenAnyIP(50051, listenOptions =>
    {
        listenOptions.Protocols = HttpProtocols.Http2;
    });
});

var app = builder.Build();

// Map endpoints
app.MapGet("/", () => Results.Ok(new { 
    service = "KoreReconcile", 
    version = "77777.7.7",
    status = "running",
    endpoints = new[] { "/health", "/api/reconcile/*", "gRPC:50051" }
}));
app.MapHealthChecks("/health");
app.MapHealthChecks("/health/ready");
app.MapGrpcService<ReconcileGrpcService>();
app.MapGrpcReflectionService();

app.Run();
