FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
LABEL version="7.7.7"
WORKDIR /app
EXPOSE 8081
EXPOSE 50051

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY ["KorePulse.Module/KorePulse.Module.csproj", "KorePulse.Module/"]
COPY ["KorePulse.Module/packages.lock.json", "KorePulse.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
COPY ["RailSync.Module/RailSync.Module.csproj", "RailSync.Module/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
COPY ["src/KoreNet.Messaging/KoreNet.Messaging.csproj", "src/KoreNet.Messaging/"]
RUN dotnet restore "KorePulse.Module/KorePulse.Module.csproj" --locked-mode
COPY . .
WORKDIR "/src/KorePulse.Module"
RUN dotnet build "KorePulse.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "KorePulse.Module.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENV ASPNETCORE_ENVIRONMENT=Production
ENV ASPNETCORE_URLS=http://+:8081
ENV ORCHESTRATION_LEVEL=Military
ENV CATEGORY=infrastructure
ENTRYPOINT ["dotnet", "KorePulse.Module.dll"]
