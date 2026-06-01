FROM mcr.microsoft.com/dotnet/aspnet:10.0-noble AS base
LABEL version="7.7.7"
LABEL maintainer="KoreNation Engineering"
LABEL description="KoreNation Genesis Module - sovereign state machine, S.A.T.O.S.H.I. settlement, KoreNet connectivity"
WORKDIR /app
EXPOSE 8082
EXPOSE 50053

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src

COPY ["Directory.Build.props", "./"]
COPY ["Directory.Build.targets", "./"]
COPY . .

RUN find . -name "packages.lock.json" -delete

RUN dotnet restore "KoreNation.Genesis.Module/KoreNation.Genesis.Module.csproj" -p:RestorePackagesWithLockFile=false -p:NuGetAuditMode=direct

WORKDIR "/src/KoreNation.Genesis.Module"
RUN dotnet build "KoreNation.Genesis.Module.csproj" -c Release -p:RestorePackagesWithLockFile=false -p:TreatWarningsAsErrors=false -p:NuGetAuditMode=direct

FROM build AS publish
RUN dotnet publish "KoreNation.Genesis.Module.csproj" -c Release -o /app/publish -p:ErrorOnDuplicatePublishOutputFiles=false -p:RestorePackagesWithLockFile=false -p:TreatWarningsAsErrors=false

FROM base AS final
RUN groupadd --system --gid 3000 korenet && \
    useradd --system --uid 1001 --gid 3000 --no-create-home koreuser
WORKDIR /app
COPY --from=publish /app/publish .
USER 1001:3000
ENTRYPOINT ["dotnet", "KoreNation.Genesis.Module.dll"]
