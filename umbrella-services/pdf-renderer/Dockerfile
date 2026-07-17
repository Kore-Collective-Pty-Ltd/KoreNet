# Umbrella PDF Renderer - Signed PDF generation; queued for approval
FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
WORKDIR /app
EXPOSE 8080

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src

RUN mkdir -p /src/UmbrellaPdfRenderer
WORKDIR /src/UmbrellaPdfRenderer

RUN echo '<Project Sdk="Microsoft.NET.Sdk.Web">' > UmbrellaPdfRenderer.csproj && \
    echo '  <PropertyGroup>' >> UmbrellaPdfRenderer.csproj && \
    echo '    <TargetFramework>net10.0</TargetFramework>' >> UmbrellaPdfRenderer.csproj && \
    echo '    <Nullable>enable</Nullable>' >> UmbrellaPdfRenderer.csproj && \
    echo '    <ImplicitUsings>enable</ImplicitUsings>' >> UmbrellaPdfRenderer.csproj && \
    echo '  </PropertyGroup>' >> UmbrellaPdfRenderer.csproj && \
    echo '</Project>' >> UmbrellaPdfRenderer.csproj

RUN echo 'var builder = WebApplication.CreateBuilder(args);' > Program.cs && \
    echo 'builder.Services.AddHealthChecks();' >> Program.cs && \
    echo 'var app = builder.Build();' >> Program.cs && \
    echo 'app.MapHealthChecks("/health/live");' >> Program.cs && \
    echo 'app.MapHealthChecks("/health/ready");' >> Program.cs && \
    echo 'app.MapGet("/", () => new { service = "umbrella-pdf-renderer", version = "7.7.7", status = "running", mode = "PRODUCTION" });' >> Program.cs && \
    echo 'app.MapGet("/pdf/queue", () => new { pendingRender = 0, pendingApproval = 0, completed = 0 });' >> Program.cs && \
    echo 'app.MapGet("/pdf/render", () => new { message = "PDF rendering endpoint - requires approval gate" });' >> Program.cs && \
    echo 'app.Run();' >> Program.cs

RUN dotnet restore
RUN dotnet publish -c Release -o /app/publish

FROM base AS final
WORKDIR /app
COPY --from=build /app/publish .

ENV ASPNETCORE_URLS=http://+:8080

ENTRYPOINT ["dotnet", "UmbrellaPdfRenderer.dll"]
