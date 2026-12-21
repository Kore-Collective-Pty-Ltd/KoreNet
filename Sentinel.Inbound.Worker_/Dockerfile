FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
WORKDIR /app

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
ARG BUILD_CONFIGURATION=Release
WORKDIR /src
COPY . .

COPY ["Sentinel.Inbound.Worker/Sentinel.Inbound.Worker.csproj", "Sentinel.Inbound.Worker/"]
COPY ["Sentinel.Inbound.Module/Sentinel.Inbound.Module.csproj", "Sentinel.Inbound.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]

RUN dotnet restore "Sentinel.Inbound.Worker/Sentinel.Inbound.Worker.csproj"

COPY Sentinel.Inbound.Worker/ Sentinel.Inbound.Worker/
COPY Sentinel.Inbound.Module/ Sentinel.Inbound.Module/
COPY Common.Fabric/ Common.Fabric/
COPY KoreNet.Common/ KoreNet.Common/
COPY Fabric.Data/ Fabric.Data/

WORKDIR "/src/Sentinel.Inbound.Worker"
RUN dotnet build "Sentinel.Inbound.Worker.csproj" -c $BUILD_CONFIGURATION -o /app/build

FROM build AS publish
ARG BUILD_CONFIGURATION=Release
RUN dotnet publish "Sentinel.Inbound.Worker.csproj" -c $BUILD_CONFIGURATION -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .

ENV ASPNETCORE_ENVIRONMENT=Production
ENV DOTNET_RUNNING_IN_CONTAINER=true

ENTRYPOINT ["dotnet", "Sentinel.Inbound.Worker.dll"]
