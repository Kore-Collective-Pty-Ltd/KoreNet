FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY Directory.Build.props ./
COPY Directory.Build.targets ./
COPY KoreTradeX.Module/KoreTradeX.Module.csproj KoreTradeX.Module/
COPY Common.Fabric/Common.Fabric.csproj Common.Fabric/
COPY Fabric.Data/Fabric.Data.csproj Fabric.Data/
COPY KoreNet.Common/KoreNet.Common.csproj KoreNet.Common/
COPY src/KoreNet.Messaging/KoreNet.Messaging.csproj src/KoreNet.Messaging/
COPY RailSync.Contracts/RailSync.Contracts.csproj RailSync.Contracts/
COPY Fabric.Data/Protos/ Fabric.Data/Protos/
RUN dotnet restore "KoreTradeX.Module/KoreTradeX.Module.csproj"

COPY KoreTradeX.Module/ KoreTradeX.Module/
COPY Common.Fabric/ Common.Fabric/
COPY Fabric.Data/ Fabric.Data/
COPY KoreNet.Common/ KoreNet.Common/
COPY src/KoreNet.Messaging/ src/KoreNet.Messaging/
COPY RailSync.Contracts/ RailSync.Contracts/
RUN dotnet publish "KoreTradeX.Module/KoreTradeX.Module.csproj" \
	--configuration Release \
	--no-restore \
	--output /app/publish \
	/p:UseAppHost=false

FROM mcr.microsoft.com/dotnet/aspnet:10.0-noble-chiseled AS final
WORKDIR /app
COPY --from=build --chown=1654:1654 /app/publish ./

USER 1654
EXPOSE 8080
ENV ASPNETCORE_ENVIRONMENT=Production \
	ASPNETCORE_URLS=http://+:8080 \
	DOTNET_EnableDiagnostics=0
ENTRYPOINT ["dotnet", "KoreTradeX.Module.dll"]
