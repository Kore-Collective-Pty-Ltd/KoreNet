// RailSync.Module Program.cs
// This file is required by Microsoft.NET.Sdk.Web but RailSync.Module is used as a library.
// The actual application entry point is in KoreNet.API/Program.cs.

using Microsoft.AspNetCore.Builder;
using Microsoft.Extensions.DependencyInjection;
using RailSync.Module;

var builder = WebApplication.CreateBuilder(args);

// Add RailSync services
builder.Services.AddControllers();
builder.Services.AddRailSyncModule();

var app = builder.Build();

app.MapControllers();
app.Run();
