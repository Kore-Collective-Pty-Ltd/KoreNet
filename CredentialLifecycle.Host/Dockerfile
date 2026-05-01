FROM mcr.microsoft.com/dotnet/aspnet:10.0-noble AS base
WORKDIR /app
EXPOSE 8080
ENV ASPNETCORE_HTTP_PORTS=8080

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src

COPY ["Directory.Build.props", "./"]
COPY ["Directory.Build.targets", "./"]
COPY . .

RUN find . -name "packages.lock.json" -delete
RUN dotnet restore "CredentialLifecycle.Host/CredentialLifecycle.Host.csproj" -p:RestorePackagesWithLockFile=false
RUN dotnet publish "CredentialLifecycle.Host/CredentialLifecycle.Host.csproj" -c Release -o /app/publish -p:RestorePackagesWithLockFile=false

FROM base AS final
WORKDIR /app
COPY --from=build /app/publish .
ENTRYPOINT ["dotnet", "CredentialLifecycle.Host.dll"]