using CoreBankingAdapters.Infrastructure;
using Microsoft.Extensions.Hosting;

var builder = Host.CreateApplicationBuilder(args);
builder.Services.AddLogging();
builder.Services.AddAdapterRegistry();
var host = builder.Build();
await host.RunAsync();
