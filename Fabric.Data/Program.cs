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
    options.UseSqlServer(builder.Configuration.GetConnectionString("FabricDb") ?? "Server=localhost;Database=FabricDb;Trusted_Connection=true;"));

builder.Services.AddGrpc();

builder.Services.Configure<Microsoft.AspNetCore.Server.Kestrel.Core.KestrelServerOptions>(options =>
{
    options.ListenAnyIP(5001, listenOptions =>
    {
        listenOptions.Protocols = Microsoft.AspNetCore.Server.Kestrel.Core.HttpProtocols.Http2;
    });
});

var app = builder.Build();

app.MapGrpcService<VaultGrpcService>();
app.MapGrpcService<PaymentsGrpcService>();

app.MapGet("/", () => "Communication with gRPC endpoints must be made through a gRPC client.");
app.MapGet("/health", () => Results.Ok(new { status = "healthy", service = "Fabric.Data" }));

app.Run();
