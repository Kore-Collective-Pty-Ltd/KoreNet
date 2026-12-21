# Umbrella Snapshotter — fail-closed one-shot stub.
# Signing is not implemented: the container writes a structured NOT_IMPLEMENTED
# error to stderr and exits 1 rather than fabricating a signed snapshot.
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

RUN echo 'Console.Error.WriteLine(System.Text.Json.JsonSerializer.Serialize(new { service = "umbrella-snapshotter", status = "NOT_IMPLEMENTED", error = "Snapshot signing is not implemented; no snapshot artifact is emitted", sink = "LOCAL_STDERR_ONLY", executionPerformed = false, signed = false }));' > Program.cs && \
    echo 'return 1;' >> Program.cs

RUN dotnet restore
RUN dotnet publish -c Release -o /app/publish

FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS final
WORKDIR /app
COPY --from=build /app/publish .

USER 1654
ENTRYPOINT ["dotnet", "UmbrellaSnapshotter.dll"]
