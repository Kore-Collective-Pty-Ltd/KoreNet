# common-fabric host image — owner repair 2026-12-25.
#
# Truthful minimal host. Common.Fabric is a shared library consumed in-process by
# fleet services; this pod never had a real API surface — the previous Dockerfile
# generated a heartbeat-only stub, and an http-echo impostor container answered
# every request (including internet scanner probes for credentials) with a static
# {"status":"healthy"} lie. This host is small and honest: real health endpoints
# and a truthful 501 for everything else, pointing callers at korewf-fabric for
# workflow-fabric APIs.
FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
RUN mkdir -p /src/CommonFabricHost && 	printf '%s
' 	'<Project Sdk="Microsoft.NET.Sdk.Web">' 	'  <PropertyGroup>' 	'    <OutputType>Exe</OutputType>' 	'    <TargetFramework>net10.0</TargetFramework>' 	'    <Nullable>enable</Nullable>' 	'    <ImplicitUsings>enable</ImplicitUsings>' 	'  </PropertyGroup>' 	'</Project>' > /src/CommonFabricHost/CommonFabricHost.csproj && 	printf '%s
' 	'var builder = WebApplication.CreateBuilder(args);' 	'var app = builder.Build();' 	'var started = DateTimeOffset.UtcNow;' 	'void Log(string msg) => Console.WriteLine(System.Text.Json.JsonSerializer.Serialize(new { timestamp = DateTimeOffset.UtcNow, severity = "INFO", source = "common-fabric", message = msg }));' 	'Log("Common.Fabric truthful host started");' 	'app.MapGet("/healthz", () => Results.Json(new { status = "healthy", module = "Common.Fabric", truthful = true, uptimeSeconds = (DateTimeOffset.UtcNow - started).TotalSeconds }));' 	'app.MapGet("/health", () => Results.Json(new { status = "healthy", module = "Common.Fabric", truthful = true }));' 	'app.MapGet("/", () => Results.Json(new { service = "common-fabric", reality = "Common.Fabric is a shared library consumed in-process by fleet services; this host exposes no standalone API surface. Agent workflow-fabric communication is served by korewf-fabric." }));' 	'app.MapFallback(() => Results.Json(new { error = "no such endpoint on common-fabric", truthful = true, hint = "Common.Fabric functionality runs in-process inside consuming services; use korewf-fabric for workflow fabric APIs" }, statusCode: 501));' 	'_ = Task.Run(async () => { while (true) { await Task.Delay(TimeSpan.FromSeconds(300)); Log("Common.Fabric host heartbeat"); } });' 	'await app.RunAsync();' > /src/CommonFabricHost/Program.cs
WORKDIR "/src/CommonFabricHost"
RUN dotnet publish "CommonFabricHost.csproj" -c Release -o /app/publish

FROM mcr.microsoft.com/dotnet/aspnet:10.0
WORKDIR /app
ENV ASPNETCORE_HTTP_PORTS=8080
EXPOSE 8080
COPY --from=build /app/publish .
ENTRYPOINT ["dotnet", "CommonFabricHost.dll"]
