FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
LABEL version="7.7.7"
WORKDIR /app
EXPOSE 80
EXPOSE 50051

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src

COPY ["KoreCardOrchestrator.Module/KoreCardOrchestrator.Module.csproj", "KoreCardOrchestrator.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
COPY ["KoreCardGateway.Module/KoreCardGateway.Module.csproj", "KoreCardGateway.Module/"]
COPY ["KoreVirtualCardManager.Module/KoreVirtualCardManager.Module.csproj", "KoreVirtualCardManager.Module/"]
COPY ["CardCorrespondence.Module/CardCorrespondence.Module.csproj", "CardCorrespondence.Module/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]

RUN dotnet restore "KoreCardOrchestrator.Module/KoreCardOrchestrator.Module.csproj"

COPY . .
WORKDIR "/src/KoreCardOrchestrator.Module"
RUN dotnet build "KoreCardOrchestrator.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "KoreCardOrchestrator.Module.csproj" -c Release -o /app/publish

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENTRYPOINT ["dotnet", "KoreCardOrchestrator.Module.dll"]
