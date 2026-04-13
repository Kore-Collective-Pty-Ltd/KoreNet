FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
LABEL version="7.7.7"
WORKDIR /app
EXPOSE 8080
EXPOSE 50051

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src

# Copy build props and all project files for restore
COPY ["Directory.Build.props", "./"]
COPY ["Directory.Build.targets", "./"]
COPY . .

# Remove stale lock files
RUN find . -name "packages.lock.json" -delete

RUN dotnet restore "Genesis.Reconcile.Service/Genesis.Reconcile.Service.csproj" -p:RestorePackagesWithLockFile=false

WORKDIR "/src/Genesis.Reconcile.Service"
RUN dotnet build "Genesis.Reconcile.Service.csproj" -c Release -o /app/build -p:RestorePackagesWithLockFile=false

FROM build AS publish
RUN dotnet publish "Genesis.Reconcile.Service.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENV ASPNETCORE_ENVIRONMENT=Production
ENV ASPNETCORE_URLS=http://+:8080
ENV GENESIS_MODE=EXECUTE
ENV GENESIS_RUN_ID=GENESIS-EXECUTE-20251229-001
ENTRYPOINT ["dotnet", "Genesis.Reconcile.Service.dll"]
