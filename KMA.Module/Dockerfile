FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
LABEL version="7.7.7"
WORKDIR /app
EXPOSE 8080
EXPOSE 50051

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY ["KMA.Module/KMA.Module.csproj", "KMA.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
COPY ["KoreCardGateway.Module/KoreCardGateway.Module.csproj", "KoreCardGateway.Module/"]
COPY ["RailSync.Module/RailSync.Module.csproj", "RailSync.Module/"]
COPY ["src/KoreNet.Messaging/KoreNet.Messaging.csproj", "src/KoreNet.Messaging/"]
RUN dotnet restore "KMA.Module/KMA.Module.csproj"
COPY . .
WORKDIR "/src/KMA.Module"
RUN dotnet build "KMA.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "KMA.Module.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
# Explicitly copy wwwroot for static file serving
COPY --from=build /src/KMA.Module/wwwroot ./wwwroot/
ENV ASPNETCORE_ENVIRONMENT=Production
ENV ASPNETCORE_URLS=http://+:8080
ENV ORCHESTRATION_LEVEL=Military
ENV CATEGORY=kma-payment
ENV KMA_PROTOCOL_VERSION=1.0
ENTRYPOINT ["dotnet", "KMA.Module.dll"]
