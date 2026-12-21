FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
LABEL version="7.7.7"
WORKDIR /app
EXPOSE 8080
EXPOSE 50051

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY ["GBCC.PerBankAutomation.Module/GBCC.PerBankAutomation.Module.csproj", "GBCC.PerBankAutomation.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
COPY ["RailSync.Module/RailSync.Module.csproj", "RailSync.Module/"]
COPY ["RailSync.Contracts/RailSync.Contracts.csproj", "RailSync.Contracts/"]
COPY ["KoreNet.Sentinel.Contracts/KoreNet.Sentinel.Contracts.csproj", "KoreNet.Sentinel.Contracts/"]
COPY ["src/KoreNet.Messaging/KoreNet.Messaging.csproj", "src/KoreNet.Messaging/"]
RUN dotnet restore "GBCC.PerBankAutomation.Module/GBCC.PerBankAutomation.Module.csproj"
COPY . .
WORKDIR "/src/GBCC.PerBankAutomation.Module"
RUN dotnet build "GBCC.PerBankAutomation.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "GBCC.PerBankAutomation.Module.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENV ASPNETCORE_ENVIRONMENT=Production
ENV ASPNETCORE_URLS=http://+:8080
ENV GBCC_MODE=STANDARD
ENV LIVE_ENFORCEMENT=true
ENV DRY_RUN=false
ENV LICK_VARIANT=sovereign
ENV CATEGORY=governance
ENTRYPOINT ["dotnet", "GBCC.PerBankAutomation.Module.dll"]
