using KoreISO20022.Module.Services;
using Common.Fabric;
using Microsoft.AspNetCore.Builder;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen();

builder.Services.AddHttpClient();

builder.Services.AddCommonFabric(builder.Configuration);

builder.Services.AddScoped<IISO20022MappingService, ISO20022MappingService>();
builder.Services.AddScoped<IDualLayerValidatorService, DualLayerValidatorService>();
builder.Services.AddSingleton<IBridgeRelayService, BridgeRelayService>();
builder.Services.AddScoped<IISO20022OrchestrationService, ISO20022OrchestrationService>();
builder.Services.AddHostedService(provider => (BridgeRelayService)provider.GetRequiredService<IBridgeRelayService>());

builder.Services.AddCors(options =>
{
    options.AddDefaultPolicy(policy =>
    {
        policy.AllowAnyOrigin()
              .AllowAnyMethod()
              .AllowAnyHeader();
    });
});

var app = builder.Build();

if (app.Environment.IsDevelopment())
{
    app.UseSwagger();
    app.UseSwaggerUI();
}

app.UseCors();
app.UseAuthorization();
app.MapControllers();

app.Run();
