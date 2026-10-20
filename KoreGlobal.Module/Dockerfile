FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
LABEL version="7.7.7"
WORKDIR /app
EXPOSE 8081
EXPOSE 50051

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY ["KoreGlobal.Module/KoreGlobal.Module.csproj", "KoreGlobal.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
COPY ["src/KoreNet.Messaging/KoreNet.Messaging.csproj", "src/KoreNet.Messaging/"]
COPY ["RailSync.Contracts/RailSync.Contracts.csproj", "RailSync.Contracts/"]
RUN dotnet restore "KoreGlobal.Module/KoreGlobal.Module.csproj"
COPY . .
WORKDIR "/src/KoreGlobal.Module"
RUN dotnet build "KoreGlobal.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "KoreGlobal.Module.csproj" -c Release -o /app/publish /p:PublishSingleFile=false /p:SelfContained=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENV ASPNETCORE_ENVIRONMENT=Production
ENV ASPNETCORE_URLS=http://+:8081
ENV ORCHESTRATION_LEVEL=Military
ENV CATEGORY=routing
ENV BLOCKCHAIN_MODE=PRODUCTION
ENV BRIDGE_MODE=production
ENTRYPOINT ["dotnet", "KoreGlobal.Module.dll"]
