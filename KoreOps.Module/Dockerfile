FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
LABEL version="7.7.7"
WORKDIR /app
EXPOSE 8080

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY Directory.Build.props Directory.Build.targets ./
COPY ["KoreOps.Module/KoreOps.Module.csproj", "KoreOps.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["src/KoreNet.Messaging/KoreNet.Messaging.csproj", "src/KoreNet.Messaging/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
COPY ["Fabric.Data/Protos/korefabric.proto", "Fabric.Data/Protos/"]
RUN dotnet restore "KoreOps.Module/KoreOps.Module.csproj"
COPY KoreOps.Module/ KoreOps.Module/
COPY Common.Fabric/ Common.Fabric/
COPY src/KoreNet.Messaging/ src/KoreNet.Messaging/
COPY KoreNet.Common/ KoreNet.Common/
COPY Fabric.Data/Protos/ Fabric.Data/Protos/
WORKDIR "/src/KoreOps.Module"
RUN dotnet build "KoreOps.Module.csproj" -c Release -o /app/build

FROM build AS publish
WORKDIR "/src/KoreOps.Module"
RUN dotnet publish "KoreOps.Module.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENV ASPNETCORE_ENVIRONMENT=Production
ENV ASPNETCORE_URLS=http://+:8080
USER $APP_UID
ENTRYPOINT ["dotnet", "KoreOps.Module.dll"]
