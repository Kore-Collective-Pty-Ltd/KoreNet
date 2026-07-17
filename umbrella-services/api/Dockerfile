# Umbrella API - Approval queue + evidence index
FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
WORKDIR /app
EXPOSE 8080
EXPOSE 50051

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src

# Create a minimal ASP.NET Core application for umbrella-api
RUN mkdir -p /src/UmbrellaApi
WORKDIR /src/UmbrellaApi

# Create project file
RUN echo '<Project Sdk="Microsoft.NET.Sdk.Web">' > UmbrellaApi.csproj && \
    echo '  <PropertyGroup>' >> UmbrellaApi.csproj && \
    echo '    <TargetFramework>net10.0</TargetFramework>' >> UmbrellaApi.csproj && \
    echo '    <Nullable>enable</Nullable>' >> UmbrellaApi.csproj && \
    echo '    <ImplicitUsings>enable</ImplicitUsings>' >> UmbrellaApi.csproj && \
    echo '  </PropertyGroup>' >> UmbrellaApi.csproj && \
    echo '  <ItemGroup>' >> UmbrellaApi.csproj && \
    echo '    <PackageReference Include="Grpc.AspNetCore" Version="2.60.0" />' >> UmbrellaApi.csproj && \
    echo '    <PackageReference Include="Grpc.AspNetCore.Server.Reflection" Version="2.60.0" />' >> UmbrellaApi.csproj && \
    echo '  </ItemGroup>' >> UmbrellaApi.csproj && \
    echo '</Project>' >> UmbrellaApi.csproj

# Create Program.cs
RUN echo 'var builder = WebApplication.CreateBuilder(args);' > Program.cs && \
    echo 'builder.Services.AddGrpc();' >> Program.cs && \
    echo 'builder.Services.AddGrpcReflection();' >> Program.cs && \
    echo 'builder.Services.AddHealthChecks();' >> Program.cs && \
    echo 'var app = builder.Build();' >> Program.cs && \
    echo 'app.MapHealthChecks("/health/live");' >> Program.cs && \
    echo 'app.MapHealthChecks("/health/ready");' >> Program.cs && \
    echo 'app.MapGet("/", () => new { service = "umbrella-api", version = "7.7.7", status = "running", mode = "PRODUCTION", dispatchMode = Environment.GetEnvironmentVariable("UMBRELLA_EXTERNAL_DISPATCH_MODE") ?? "APPROVAL_REQUIRED" });' >> Program.cs && \
    echo 'app.MapGet("/api/approvals", () => new { queue = new string[] {}, pending = 0, approved = 0, rejected = 0 });' >> Program.cs && \
    echo 'app.MapGet("/api/evidence", () => new { index = new string[] {}, total = 0 });' >> Program.cs && \
    echo 'app.MapGrpcReflectionService();' >> Program.cs && \
    echo 'app.Run();' >> Program.cs

RUN dotnet restore
RUN dotnet publish -c Release -o /app/publish

FROM base AS final
WORKDIR /app
COPY --from=build /app/publish .

ENV ASPNETCORE_URLS=http://+:8080
ENV UMBRELLA_EXTERNAL_DISPATCH_MODE=APPROVAL_REQUIRED

ENTRYPOINT ["dotnet", "UmbrellaApi.dll"]
