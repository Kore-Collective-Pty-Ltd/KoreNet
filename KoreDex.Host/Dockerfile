FROM mcr.microsoft.com/dotnet/aspnet:10.0-noble AS base
LABEL version="77.7.9" \
      org.opencontainers.image.title="KoreDex" \
      org.opencontainers.image.vendor="KoreNet" \
      org.korenet.sovereignty="sovereign" \
      org.opencontainers.image.licenses="Proprietary"
WORKDIR /app
EXPOSE 8080
RUN groupadd -r korenet && useradd -r -g korenet -u 10001 korenet
ENV DOTNET_RUNNING_IN_CONTAINER=true
ENV DOTNET_SYSTEM_GLOBALIZATION_INVARIANT=false
ENV ASPNETCORE_HTTP_PORTS=8080
USER korenet

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY ["Directory.Build.props", "./"]
COPY ["Directory.Build.targets", "./"]
COPY . .
RUN find . -name "packages.lock.json" -delete
RUN dotnet restore "KoreDex.Host/KoreDex.Host.csproj" -p:RestorePackagesWithLockFile=false -p:NuGetAuditMode=direct -p:TreatWarningsAsErrors=false
RUN dotnet publish "KoreDex.Host/KoreDex.Host.csproj" -c Release -o /app/publish /p:UseAppHost=false -p:RestorePackagesWithLockFile=false -p:TreatWarningsAsErrors=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENTRYPOINT ["dotnet", "KoreDex.Host.dll"]
