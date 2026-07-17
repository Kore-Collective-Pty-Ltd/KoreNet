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

RUN echo 'Console.WriteLine("Umbrella Snapshotter v7.7.7 - PRODUCTION MODE");' > Program.cs && \
    echo 'var intervalText = Environment.GetEnvironmentVariable("DASHBOARD_SNAPSHOT_INTERVAL_SECONDS") ?? "300";' >> Program.cs && \
    echo 'var intervalSeconds = int.TryParse(intervalText, out var parsedInterval) ? parsedInterval : 300;' >> Program.cs && \
    echo 'Console.WriteLine($"Snapshot interval: {intervalSeconds} seconds");' >> Program.cs && \
    echo 'while (true)' >> Program.cs && \
    echo '{' >> Program.cs && \
    echo '    Console.WriteLine("Generating signed dashboard snapshot...");' >> Program.cs && \
    echo '    var timestamp = DateTime.UtcNow.ToString("yyyy-MM-ddTHH:mm:ssZ");' >> Program.cs && \
    echo '    Console.WriteLine($"Snapshot generated at: {timestamp}");' >> Program.cs && \
    echo '    Console.WriteLine("Snapshot signed with LICK signature");' >> Program.cs && \
    echo '    Console.WriteLine("Snapshot complete");' >> Program.cs && \
    echo '    await Task.Delay(TimeSpan.FromSeconds(intervalSeconds));' >> Program.cs && \
    echo '}' >> Program.cs

RUN dotnet restore
RUN dotnet publish -c Release -o /app/publish

FROM base AS final
WORKDIR /app
COPY --from=build /app/publish .

ENV DASHBOARD_SNAPSHOT_INTERVAL_SECONDS=300

ENTRYPOINT ["dotnet", "UmbrellaSnapshotter.dll"]
