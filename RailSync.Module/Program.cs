// This file exists only to satisfy the Microsoft.NET.Sdk.Web requirement for an entry point.
// RailSync.Module is used as a library by KoreNet.API, not as a standalone application.
// The actual application entry point is in KoreNet.API/Program.cs.

// Minimal entry point to satisfy the SDK requirement
var builder = WebApplication.CreateBuilder(args);
var app = builder.Build();
app.Run();
