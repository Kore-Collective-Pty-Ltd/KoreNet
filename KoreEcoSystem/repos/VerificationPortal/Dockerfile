FROM mcr.microsoft.com/dotnet/aspnet:10.0-noble AS base
WORKDIR /app
EXPOSE 80

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src

COPY ["KoreEcoSystem/repos/VerificationPortal/src/VerificationPortal.Api/VerificationPortal.Api.csproj", "KoreEcoSystem/repos/VerificationPortal/src/VerificationPortal.Api/"]
COPY ["KoreEcoSystem/repos/VerificationPortal/src/VerificationPortal.Core/VerificationPortal.Core.csproj", "KoreEcoSystem/repos/VerificationPortal/src/VerificationPortal.Core/"]
COPY ["KoreEcoSystem/repos/VerificationPortal/src/VerificationPortal.Infrastructure/VerificationPortal.Infrastructure.csproj", "KoreEcoSystem/repos/VerificationPortal/src/VerificationPortal.Infrastructure/"]
COPY ["KoreEcoSystem/repos/VerificationPortal/src/VerificationPortal.Service/VerificationPortal.Service.csproj", "KoreEcoSystem/repos/VerificationPortal/src/VerificationPortal.Service/"]
COPY ["KoreEcoSystem/repos/VerificationPortal/Directory.Build.props", "KoreEcoSystem/repos/VerificationPortal/"]
COPY ["KoreEcoSystem/repos/VerificationPortal/Directory.Packages.props", "KoreEcoSystem/repos/VerificationPortal/"]

RUN dotnet restore "KoreEcoSystem/repos/VerificationPortal/src/VerificationPortal.Api/VerificationPortal.Api.csproj"

COPY ["KoreEcoSystem/repos/VerificationPortal/src/", "KoreEcoSystem/repos/VerificationPortal/src/"]

WORKDIR "/src/KoreEcoSystem/repos/VerificationPortal/src/VerificationPortal.Api"
RUN dotnet build "VerificationPortal.Api.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "VerificationPortal.Api.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .

ENV ASPNETCORE_ENVIRONMENT=Production

HEALTHCHECK --interval=30s --timeout=10s --start-period=10s --retries=3 \
    CMD curl -f http://localhost:80/healthz || exit 1

ENTRYPOINT ["dotnet", "VerificationPortal.Api.dll"]
