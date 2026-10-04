FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
LABEL version="7.7.7"
WORKDIR /app
EXPOSE 8082
EXPOSE 50051

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY ["Directory.Build.props", "./"]
COPY ["Directory.Build.targets", "./"]
COPY ["KoreAudit.Module/KoreAudit.Module.csproj", "KoreAudit.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
COPY ["RailSync.Contracts/RailSync.Contracts.csproj", "RailSync.Contracts/"]
COPY ["src/KoreNet.Messaging/KoreNet.Messaging.csproj", "src/KoreNet.Messaging/"]
RUN dotnet restore "KoreAudit.Module/KoreAudit.Module.csproj"
COPY . .
WORKDIR "/src/KoreAudit.Module"
RUN dotnet build "KoreAudit.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "KoreAudit.Module.csproj" -c Release -o /app/publish /p:PublishSingleFile=false /p:SelfContained=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENV ASPNETCORE_ENVIRONMENT=Production
ENV ASPNETCORE_URLS=http://+:8082
ENV ORCHESTRATION_LEVEL=Military
ENV CATEGORY=compliance
ENV BLOCKCHAIN_MODE=PRODUCTION
ENTRYPOINT ["dotnet", "KoreAudit.Module.dll"]
