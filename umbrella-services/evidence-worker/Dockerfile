# Umbrella Evidence Worker - Event ingestion + blocker classification + signed evidence bundles
FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
WORKDIR /app
EXPOSE 8080

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src

RUN mkdir -p /src/UmbrellaEvidenceWorker
WORKDIR /src/UmbrellaEvidenceWorker

RUN echo '<Project Sdk="Microsoft.NET.Sdk.Web">' > UmbrellaEvidenceWorker.csproj && \
    echo '  <PropertyGroup>' >> UmbrellaEvidenceWorker.csproj && \
    echo '    <TargetFramework>net10.0</TargetFramework>' >> UmbrellaEvidenceWorker.csproj && \
    echo '    <Nullable>enable</Nullable>' >> UmbrellaEvidenceWorker.csproj && \
    echo '    <ImplicitUsings>enable</ImplicitUsings>' >> UmbrellaEvidenceWorker.csproj && \
    echo '  </PropertyGroup>' >> UmbrellaEvidenceWorker.csproj && \
    echo '</Project>' >> UmbrellaEvidenceWorker.csproj

RUN echo 'if (args.SequenceEqual(new[] { "--healthcheck" })) { using var handler = new HttpClientHandler { AllowAutoRedirect = false, UseProxy = false }; using var client = new HttpClient(handler) { Timeout = TimeSpan.FromSeconds(5) }; try { using var response = await client.GetAsync("http://127.0.0.1:8080/health/live"); Environment.ExitCode = response.IsSuccessStatusCode ? 0 : 1; } catch (Exception error) when (error is HttpRequestException or TaskCanceledException) { Environment.ExitCode = 1; } return; }' > Program.cs && \
    echo 'var builder = WebApplication.CreateBuilder(args);' >> Program.cs && \
    echo 'builder.Services.AddHealthChecks();' >> Program.cs && \
    echo 'var app = builder.Build();' >> Program.cs && \
    echo 'app.MapHealthChecks("/health/live");' >> Program.cs && \
    echo 'app.MapGet("/health/ready", Unavailable);' >> Program.cs && \
    echo 'app.MapGet("/", Unavailable);' >> Program.cs && \
    echo 'app.MapGet("/evidence/ingest", Unavailable);' >> Program.cs && \
    echo 'app.MapGet("/evidence/bundles", Unavailable);' >> Program.cs && \
    echo 'IResult Unavailable(HttpContext context) => Results.Json(new { service = "umbrella-evidence-worker", status = "NOT_IMPLEMENTED", error = "Evidence ingestion and bundle signing are not implemented", correlationId = context.TraceIdentifier, executionPerformed = false }, statusCode: 503);' >> Program.cs && \
    echo 'app.Run();' >> Program.cs

RUN dotnet restore
RUN dotnet publish -c Release -o /app/publish

FROM base AS final
WORKDIR /app
COPY --from=build /app/publish .

USER 1654
ENV ASPNETCORE_URLS=http://+:8080

HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 CMD ["dotnet", "UmbrellaEvidenceWorker.dll", "--healthcheck"]
ENTRYPOINT ["dotnet", "UmbrellaEvidenceWorker.dll"]
