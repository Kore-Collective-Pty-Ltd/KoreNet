# Umbrella Dashboard - UI
FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
WORKDIR /app
EXPOSE 8080

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src

RUN mkdir -p /src/UmbrellaDashboard
WORKDIR /src/UmbrellaDashboard

RUN echo '<Project Sdk="Microsoft.NET.Sdk.Web">' > UmbrellaDashboard.csproj && \
    echo '  <PropertyGroup>' >> UmbrellaDashboard.csproj && \
    echo '    <TargetFramework>net10.0</TargetFramework>' >> UmbrellaDashboard.csproj && \
    echo '    <Nullable>enable</Nullable>' >> UmbrellaDashboard.csproj && \
    echo '    <ImplicitUsings>enable</ImplicitUsings>' >> UmbrellaDashboard.csproj && \
    echo '  </PropertyGroup>' >> UmbrellaDashboard.csproj && \
    echo '</Project>' >> UmbrellaDashboard.csproj

RUN echo 'var builder = WebApplication.CreateBuilder(args);' > Program.cs && \
    echo 'builder.Services.AddHealthChecks();' >> Program.cs && \
    echo 'var app = builder.Build();' >> Program.cs && \
    echo 'app.MapHealthChecks("/health/live");' >> Program.cs && \
    echo 'app.MapHealthChecks("/health/ready");' >> Program.cs && \
    echo 'app.MapGet("/", () => Results.Content("<!DOCTYPE html><html><head><title>Umbrella Dashboard</title></head><body><h1>Umbrella Control Plane Dashboard</h1><p>Version: 7.7.7</p><p>Mode: PRODUCTION</p></body></html>", "text/html"));' >> Program.cs && \
    echo 'app.MapGet("/dashboard", () => new { service = "umbrella-dashboard", version = "7.7.7", status = "running", mode = "PRODUCTION" });' >> Program.cs && \
    echo 'app.MapGet("/dashboard/stats", () => new { approvalsPending = 0, evidenceProcessed = 0, pdfsGenerated = 0, snapshotsTaken = 0 });' >> Program.cs && \
    echo 'app.Run();' >> Program.cs

RUN dotnet restore
RUN dotnet publish -c Release -o /app/publish

FROM base AS final
WORKDIR /app
COPY --from=build /app/publish .

ENV ASPNETCORE_URLS=http://+:8080

ENTRYPOINT ["dotnet", "UmbrellaDashboard.dll"]
