# Umbrella Snapshotter - Signed dashboard snapshots every 5 minutes
FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
WORKDIR /app

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src

RUN mkdir -p /src/UmbrellaSnapshotter
WORKDIR /src/UmbrellaSnapshotter

RUN echo '<Project Sdk="Microsoft.NET.Sdk">' > UmbrellaSnapshotter.csproj && \
    echo '  <PropertyGroup>' >> UmbrellaSnapshotter.csproj && \
    echo '    <OutputType>Exe</OutputType>' >> UmbrellaSnapshotter.csproj && \
    echo '    <TargetFramework>net10.0</TargetFramework>' >> UmbrellaSnapshotter.csproj && \
    echo '    <Nullable>enable</Nullable>' >> UmbrellaSnapshotter.csproj && \
    echo '    <ImplicitUsings>enable</ImplicitUsings>' >> UmbrellaSnapshotter.csproj && \
    echo '  </PropertyGroup>' >> UmbrellaSnapshotter.csproj && \
    echo '</Project>' >> UmbrellaSnapshotter.csproj

RUN echo 'var correlationId = Guid.NewGuid().ToString();' > Program.cs && \
    echo 'Console.Error.WriteLine(System.Text.Json.JsonSerializer.Serialize(new { eventType = "snapshot.unavailable", source = "umbrella-snapshotter", severity = "HIGH", timestampUtc = DateTimeOffset.UtcNow, correlationId, causationId = correlationId, status = "NOT_IMPLEMENTED", error = "Snapshot acquisition, persistence and signing are not implemented", executionPerformed = false, signed = false, auditDelivery = "LOCAL_STDERR_ONLY" }));' >> Program.cs && \
    echo 'return 1;' >> Program.cs

RUN dotnet restore
RUN dotnet publish -c Release -o /app/publish

FROM base AS final
WORKDIR /app
COPY --from=build /app/publish .

USER 1654
ENV DASHBOARD_SNAPSHOT_INTERVAL_SECONDS=300

ENTRYPOINT ["dotnet", "UmbrellaSnapshotter.dll"]
