FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
LABEL version="7.7.7"
WORKDIR /src
COPY . .
COPY ["src/KoreNet.SentinelEnforce/KoreNet.SentinelEnforce.csproj", "src/KoreNet.SentinelEnforce/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
COPY ["src/KoreNet.Persistence.SqlServer/KoreNet.Persistence.SqlServer.csproj", "src/KoreNet.Persistence.SqlServer/"]
COPY ["src/KoreNet.Config/KoreNet.Config.csproj", "src/KoreNet.Config/"]
COPY ["src/KoreNet.Shared.Contracts/KoreNet.Shared.Contracts.csproj", "src/KoreNet.Shared.Contracts/"]
COPY ["src/modules/KoreNet.PreGenesisReadiness/KoreNet.PreGenesisReadiness.Host/KoreNet.PreGenesisReadiness.Host.csproj", "src/modules/KoreNet.PreGenesisReadiness/KoreNet.PreGenesisReadiness.Host/"]
COPY ["src/modules/KoreNet.PreGenesisReadiness/KoreNet.PreGenesisReadiness.Application/KoreNet.PreGenesisReadiness.Application.csproj", "src/modules/KoreNet.PreGenesisReadiness/KoreNet.PreGenesisReadiness.Application/"]
COPY ["src/modules/KoreNet.PreGenesisReadiness/KoreNet.PreGenesisReadiness.Infrastructure/KoreNet.PreGenesisReadiness.Infrastructure.csproj", "src/modules/KoreNet.PreGenesisReadiness/KoreNet.PreGenesisReadiness.Infrastructure/"]
COPY ["src/modules/KoreNet.PreGenesisReadiness/KoreNet.PreGenesisReadiness.Core/KoreNet.PreGenesisReadiness.Core.csproj", "src/modules/KoreNet.PreGenesisReadiness/KoreNet.PreGenesisReadiness.Core/"]
COPY ["src/modules/KoreNet.GenesisFinalization/KoreNet.GenesisFinalization.Host/KoreNet.GenesisFinalization.Host.csproj", "src/modules/KoreNet.GenesisFinalization/KoreNet.GenesisFinalization.Host/"]
COPY ["src/modules/KoreNet.GenesisFinalization/KoreNet.GenesisFinalization.Application/KoreNet.GenesisFinalization.Application.csproj", "src/modules/KoreNet.GenesisFinalization/KoreNet.GenesisFinalization.Application/"]
COPY ["src/modules/KoreNet.GenesisFinalization/KoreNet.GenesisFinalization.Infrastructure/KoreNet.GenesisFinalization.Infrastructure.csproj", "src/modules/KoreNet.GenesisFinalization/KoreNet.GenesisFinalization.Infrastructure/"]
COPY ["src/modules/KoreNet.GenesisFinalization/KoreNet.GenesisFinalization.Core/KoreNet.GenesisFinalization.Core.csproj", "src/modules/KoreNet.GenesisFinalization/KoreNet.GenesisFinalization.Core/"]
COPY ["src/modules/KoreNet.PostGenesisVerification/KoreNet.PostGenesisVerification.Host/KoreNet.PostGenesisVerification.Host.csproj", "src/modules/KoreNet.PostGenesisVerification/KoreNet.PostGenesisVerification.Host/"]
COPY ["src/modules/KoreNet.PostGenesisVerification/KoreNet.PostGenesisVerification.Application/KoreNet.PostGenesisVerification.Application.csproj", "src/modules/KoreNet.PostGenesisVerification/KoreNet.PostGenesisVerification.Application/"]
COPY ["src/modules/KoreNet.PostGenesisVerification/KoreNet.PostGenesisVerification.Infrastructure/KoreNet.PostGenesisVerification.Infrastructure.csproj", "src/modules/KoreNet.PostGenesisVerification/KoreNet.PostGenesisVerification.Infrastructure/"]
COPY ["src/modules/KoreNet.PostGenesisVerification/KoreNet.PostGenesisVerification.Core/KoreNet.PostGenesisVerification.Core.csproj", "src/modules/KoreNet.PostGenesisVerification/KoreNet.PostGenesisVerification.Core/"]
RUN dotnet restore "src/KoreNet.SentinelEnforce/KoreNet.SentinelEnforce.csproj"
COPY src/KoreNet.SentinelEnforce/ src/KoreNet.SentinelEnforce/
COPY Common.Fabric/ Common.Fabric/
COPY KoreNet.Common/ KoreNet.Common/
COPY Fabric.Data/ Fabric.Data/
COPY src/KoreNet.Persistence.SqlServer/ src/KoreNet.Persistence.SqlServer/
COPY src/KoreNet.Config/ src/KoreNet.Config/
COPY src/KoreNet.Shared.Contracts/ src/KoreNet.Shared.Contracts/
COPY src/modules/ src/modules/
WORKDIR "/src/src/KoreNet.SentinelEnforce"
RUN dotnet build "KoreNet.SentinelEnforce.csproj" -c Release -o /app/build
RUN dotnet publish "KoreNet.SentinelEnforce.csproj" -c Release -o /app/publish

FROM mcr.microsoft.com/dotnet/aspnet:10.0
WORKDIR /app
ENV ASPNETCORE_URLS=http://+:80
EXPOSE 80
COPY --from=build /app/publish .
ENTRYPOINT ["dotnet", "KoreNet.SentinelEnforce.dll"]
