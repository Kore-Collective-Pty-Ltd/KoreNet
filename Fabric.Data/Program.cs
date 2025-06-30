using Fabric.Data.Data;
using Fabric.Data.Services;
using Microsoft.EntityFrameworkCore;
using Microsoft.AspNetCore.Builder;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Configuration;
using Microsoft.AspNetCore.Http;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddDbContext<FabricDbContext>(options =>
    options.UseSqlServer(builder.Configuration.GetConnectionString("DefaultConnection") ?? "Server=localhost;Database=FabricDb;Trusted_Connection=true;"));

builder.Services.AddGrpc();

var app = builder.Build();

app.MapGrpcService<IdentityGrpcService>();
app.MapGrpcService<VaultGrpcService>();
app.MapGrpcService<ValuesGrpcService>();

app.MapGet("/", () => "Communication with gRPC endpoints must be made through a gRPC client.");
app.MapGet("/health", () => Results.Ok(new { status = "healthy", service = "Fabric.Data" }));

app.Run();
