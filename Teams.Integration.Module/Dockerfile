FROM mcr.microsoft.com/dotnet/aspnet:10.0-noble AS base
LABEL version="7.7.7"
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
COPY ["Teams.Integration.Module/Teams.Integration.Module.csproj", "Teams.Integration.Module/"]
COPY ["KoreNet.Teams/KoreNet.Teams.csproj", "KoreNet.Teams/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
COPY ["KoreNet.Shared/KoreNet.Shared.csproj", "KoreNet.Shared/"]
COPY ["KoreNet.Config/KoreNet.Config.csproj", "KoreNet.Config/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
COPY ["RailSync.Contracts/RailSync.Contracts.csproj", "RailSync.Contracts/"]
COPY ["RailSync.Module/RailSync.Module.csproj", "RailSync.Module/"]
COPY ["src/KoreNet.Messaging/KoreNet.Messaging.csproj", "src/KoreNet.Messaging/"]

RUN dotnet restore "Teams.Integration.Module/Teams.Integration.Module.csproj"

COPY . .

WORKDIR "/src/Teams.Integration.Module"
RUN dotnet build "Teams.Integration.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "Teams.Integration.Module.csproj" -c Release -o /app/publish

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
USER $APP_UID
ENTRYPOINT ["dotnet", "Teams.Integration.Module.dll"]
