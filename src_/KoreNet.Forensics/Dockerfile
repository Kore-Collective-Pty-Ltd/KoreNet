FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
WORKDIR /app
EXPOSE 8080
EXPOSE 50051

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src

COPY ["src/KoreNet.Forensics/KoreNet.Forensics.csproj", "src/KoreNet.Forensics/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
COPY ["src/KoreNet.Persistence.SqlServer/KoreNet.Persistence.SqlServer.csproj", "src/KoreNet.Persistence.SqlServer/"]
COPY ["src/modules/KoreNet.PreGenesisReadiness/KoreNet.PreGenesisReadiness.Host/KoreNet.PreGenesisReadiness.Host.csproj", "src/modules/KoreNet.PreGenesisReadiness/KoreNet.PreGenesisReadiness.Host/"]
COPY ["src/modules/KoreNet.PreGenesisReadiness/KoreNet.PreGenesisReadiness.Application/KoreNet.PreGenesisReadiness.Application.csproj", "src/modules/KoreNet.PreGenesisReadiness/KoreNet.PreGenesisReadiness.Application/"]
COPY ["src/modules/KoreNet.PreGenesisReadiness/KoreNet.PreGenesisReadiness.Infrastructure/KoreNet.PreGenesisReadiness.Infrastructure.csproj", "src/modules/KoreNet.PreGenesisReadiness/KoreNet.PreGenesisReadiness.Infrastructure/"]
COPY ["src/modules/KoreNet.PreGenesisReadiness/KoreNet.PreGenesisReadiness.Core/KoreNet.PreGenesisReadiness.Core.csproj", "src/modules/KoreNet.PreGenesisReadiness/KoreNet.PreGenesisReadiness.Core/"]
COPY ["src/modules/KoreNet.GenesisFinalization/KoreNet.GenesisFinalization.Host/KoreNet.GenesisFinalization.Host.csproj", "src/modules/KoreNet.GenesisFinalization/KoreNet.GenesisFinalization.Host/"]
COPY ["src/modules/KoreNet.GenesisFinalization/KoreNet.GenesisFinalization.Application/KoreNet.GenesisFinalization.Application.csproj", "src/modules/KoreNet.GenesisFinalization/KoreNet.GenesisFinalization.Application/"]
COPY ["src/modules/KoreNet.GenesisFinalization/KoreNet.GenesisFinalization.Infrastructure/KoreNet.GenesisFinalization.Infrastructure.csproj", "src/modules/KoreNet.GenesisFinalization/KoreNet.GenesisFinalization.Infrastructure/"]
COPY ["src/modules/KoreNet.GenesisFinalization/KoreNet.GenesisFinalization.Core/KoreNet.GenesisFinalization.Core.csproj", "src/modules/KoreNet.GenesisFinalization/KoreNet.GenesisFinalization.Core/"]
COPY ["src/KoreNet.Config/KoreNet.Config.csproj", "src/KoreNet.Config/"]
COPY ["src/KoreNet.Shared.Contracts/KoreNet.Shared.Contracts.csproj", "src/KoreNet.Shared.Contracts/"]
COPY ["src/modules/KoreNet.PostGenesisVerification/KoreNet.PostGenesisVerification.Host/KoreNet.PostGenesisVerification.Host.csproj", "src/modules/KoreNet.PostGenesisVerification/KoreNet.PostGenesisVerification.Host/"]
COPY ["src/modules/KoreNet.PostGenesisVerification/KoreNet.PostGenesisVerification.Application/KoreNet.PostGenesisVerification.Application.csproj", "src/modules/KoreNet.PostGenesisVerification/KoreNet.PostGenesisVerification.Application/"]
COPY ["src/modules/KoreNet.PostGenesisVerification/KoreNet.PostGenesisVerification.Infrastructure/KoreNet.PostGenesisVerification.Infrastructure.csproj", "src/modules/KoreNet.PostGenesisVerification/KoreNet.PostGenesisVerification.Infrastructure/"]
COPY ["src/modules/KoreNet.PostGenesisVerification/KoreNet.PostGenesisVerification.Core/KoreNet.PostGenesisVerification.Core.csproj", "src/modules/KoreNet.PostGenesisVerification/KoreNet.PostGenesisVerification.Core/"]

RUN dotnet restore "src/KoreNet.Forensics/KoreNet.Forensics.csproj"

COPY ["src/KoreNet.Forensics/", "src/KoreNet.Forensics/"]
COPY Common.Fabric/ Common.Fabric/
COPY Fabric.Data/ Fabric.Data/
COPY src/KoreNet.Persistence.SqlServer/ src/KoreNet.Persistence.SqlServer/
COPY src/modules/ src/modules/
COPY src/KoreNet.Config/ src/KoreNet.Config/
COPY src/KoreNet.Shared.Contracts/ src/KoreNet.Shared.Contracts/
WORKDIR "/src/src/KoreNet.Forensics"
RUN dotnet build "KoreNet.Forensics.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "KoreNet.Forensics.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .

ENV ASPNETCORE_URLS=http://+:8080
ENV ASPNETCORE_ENVIRONMENT=Production

ENTRYPOINT ["dotnet", "KoreNet.Forensics.dll"]
