FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
LABEL version="7.7.7"
WORKDIR /app
EXPOSE 8080

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
# Build props govern language version and warning policy for every project below.
COPY ["Directory.Build.props", "Directory.Packages.props", "Directory.Build.targets", "global.json", "./"]
# Shared dependencies. KoreNet.Common sits at the repository root, outside src/, and is a
# transitive ProjectReference of KoreNet.Persistence.SqlServer — restore fails without it.
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
COPY ["src/KoreNet.Shared.Contracts/KoreNet.Shared.Contracts.csproj", "src/KoreNet.Shared.Contracts/"]
COPY ["src/KoreNet.Config/KoreNet.Config.csproj", "src/KoreNet.Config/"]
COPY ["src/KoreNet.Persistence.SqlServer/KoreNet.Persistence.SqlServer.csproj", "src/KoreNet.Persistence.SqlServer/"]
COPY ["src/KoreNet.Ops.Domain/KoreNet.Ops.Domain.csproj", "src/KoreNet.Ops.Domain/"]
# Genesis module projects
COPY ["src/modules/KoreNet.PreGenesisReadiness/KoreNet.PreGenesisReadiness.Core/KoreNet.PreGenesisReadiness.Core.csproj", "src/modules/KoreNet.PreGenesisReadiness/KoreNet.PreGenesisReadiness.Core/"]
COPY ["src/modules/KoreNet.PreGenesisReadiness/KoreNet.PreGenesisReadiness.Application/KoreNet.PreGenesisReadiness.Application.csproj", "src/modules/KoreNet.PreGenesisReadiness/KoreNet.PreGenesisReadiness.Application/"]
COPY ["src/modules/KoreNet.PreGenesisReadiness/KoreNet.PreGenesisReadiness.Infrastructure/KoreNet.PreGenesisReadiness.Infrastructure.csproj", "src/modules/KoreNet.PreGenesisReadiness/KoreNet.PreGenesisReadiness.Infrastructure/"]
COPY ["src/modules/KoreNet.PreGenesisReadiness/KoreNet.PreGenesisReadiness.Host/KoreNet.PreGenesisReadiness.Host.csproj", "src/modules/KoreNet.PreGenesisReadiness/KoreNet.PreGenesisReadiness.Host/"]
COPY ["src/modules/KoreNet.GenesisFinalization/KoreNet.GenesisFinalization.Core/KoreNet.GenesisFinalization.Core.csproj", "src/modules/KoreNet.GenesisFinalization/KoreNet.GenesisFinalization.Core/"]
COPY ["src/modules/KoreNet.GenesisFinalization/KoreNet.GenesisFinalization.Application/KoreNet.GenesisFinalization.Application.csproj", "src/modules/KoreNet.GenesisFinalization/KoreNet.GenesisFinalization.Application/"]
COPY ["src/modules/KoreNet.GenesisFinalization/KoreNet.GenesisFinalization.Infrastructure/KoreNet.GenesisFinalization.Infrastructure.csproj", "src/modules/KoreNet.GenesisFinalization/KoreNet.GenesisFinalization.Infrastructure/"]
COPY ["src/modules/KoreNet.GenesisFinalization/KoreNet.GenesisFinalization.Host/KoreNet.GenesisFinalization.Host.csproj", "src/modules/KoreNet.GenesisFinalization/KoreNet.GenesisFinalization.Host/"]
COPY ["src/modules/KoreNet.PostGenesisVerification/KoreNet.PostGenesisVerification.Core/KoreNet.PostGenesisVerification.Core.csproj", "src/modules/KoreNet.PostGenesisVerification/KoreNet.PostGenesisVerification.Core/"]
COPY ["src/modules/KoreNet.PostGenesisVerification/KoreNet.PostGenesisVerification.Application/KoreNet.PostGenesisVerification.Application.csproj", "src/modules/KoreNet.PostGenesisVerification/KoreNet.PostGenesisVerification.Application/"]
COPY ["src/modules/KoreNet.PostGenesisVerification/KoreNet.PostGenesisVerification.Infrastructure/KoreNet.PostGenesisVerification.Infrastructure.csproj", "src/modules/KoreNet.PostGenesisVerification/KoreNet.PostGenesisVerification.Infrastructure/"]
COPY ["src/modules/KoreNet.PostGenesisVerification/KoreNet.PostGenesisVerification.Host/KoreNet.PostGenesisVerification.Host.csproj", "src/modules/KoreNet.PostGenesisVerification/KoreNet.PostGenesisVerification.Host/"]
COPY ["src/KoreNet.Ops.Dashboard/KoreNet.Ops.Dashboard.csproj", "src/KoreNet.Ops.Dashboard/"]
RUN dotnet restore "src/KoreNet.Ops.Dashboard/KoreNet.Ops.Dashboard.csproj"

COPY KoreNet.Common/ KoreNet.Common/
COPY src/ src/
WORKDIR "/src/src/KoreNet.Ops.Dashboard"
RUN dotnet build "KoreNet.Ops.Dashboard.csproj" -c Release -o /app/build

FROM build AS publish
WORKDIR "/src/src/KoreNet.Ops.Dashboard"
RUN dotnet publish "KoreNet.Ops.Dashboard.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENV ASPNETCORE_ENVIRONMENT=Production
ENV ASPNETCORE_URLS=http://+:8080
ENTRYPOINT ["dotnet", "KoreNet.Ops.Dashboard.dll"]
