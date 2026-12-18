FROM mcr.microsoft.com/dotnet/aspnet:10.0-noble AS base
LABEL version="7.7.9"
WORKDIR /app
EXPOSE 8080
EXPOSE 50051

RUN apt-get update && apt-get install -y \
    curl \
    wget \
    netcat-openbsd \
    dnsutils \
    && rm -rf /var/lib/apt/lists/*

ENV DOTNET_RUNNING_IN_CONTAINER=true
ENV DOTNET_SYSTEM_GLOBALIZATION_INVARIANT=false
ENV ASPNETCORE_HTTP_PORTS=8080

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src

COPY ["Directory.Build.props", "Directory.Build.targets", "Directory.Packages.props", "global.json", "./"]
COPY ["MSTeamsNotification.Module/MSTeamsNotification.Module.csproj", "MSTeamsNotification.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
COPY ["RailSync.Contracts/RailSync.Contracts.csproj", "RailSync.Contracts/"]
COPY ["KoreNet.Sentinel.Contracts/KoreNet.Sentinel.Contracts.csproj", "KoreNet.Sentinel.Contracts/"]
COPY ["RailSync.Module/RailSync.Module.csproj", "RailSync.Module/"]
COPY ["src/KoreNet.Messaging/KoreNet.Messaging.csproj", "src/KoreNet.Messaging/"]

RUN dotnet restore "MSTeamsNotification.Module/MSTeamsNotification.Module.csproj"

COPY . .

WORKDIR "/src/MSTeamsNotification.Module"
RUN dotnet build "MSTeamsNotification.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "MSTeamsNotification.Module.csproj" -c Release -o /app/publish

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
USER $APP_UID
ENTRYPOINT ["dotnet", "MSTeamsNotification.Module.dll"]
