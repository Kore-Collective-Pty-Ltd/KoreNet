FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
LABEL version="7.7.7"
WORKDIR /app
EXPOSE 8080
EXPOSE 50051

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY ["Directory.Build.props", "./"]
COPY ["Directory.Build.targets", "./"]
COPY ["Sentinel.Module/Sentinel.Module.csproj", "Sentinel.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
COPY ["RailSync.Contracts/RailSync.Contracts.csproj", "RailSync.Contracts/"]
COPY ["src/KoreNet.Messaging/KoreNet.Messaging.csproj", "src/KoreNet.Messaging/"]
RUN dotnet restore "Sentinel.Module/Sentinel.Module.csproj"
COPY . .
WORKDIR "/src/Sentinel.Module"
RUN dotnet build "Sentinel.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "Sentinel.Module.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENV ASPNETCORE_ENVIRONMENT=Production
ENV ASPNETCORE_URLS=http://+:8080
ENV GRPC_PORT=50051
ENV SENTINEL_MODE=LIVE
ENV ESCALATION_HUMAN_GATE=bryan@korenet.cloud
ENTRYPOINT ["dotnet", "Sentinel.Module.dll"]
