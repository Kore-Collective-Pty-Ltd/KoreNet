FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
LABEL version="7.7.7"
WORKDIR /app
EXPOSE 80
EXPOSE 443

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY ["KoreVirtualCardManager.Module/KoreVirtualCardManager.Module.csproj", "KoreVirtualCardManager.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
COPY ["KoreCardGateway.Module/KoreCardGateway.Module.csproj", "KoreCardGateway.Module/"]
RUN dotnet restore "KoreVirtualCardManager.Module/KoreVirtualCardManager.Module.csproj"
COPY . .
WORKDIR "/src/KoreVirtualCardManager.Module"
RUN dotnet build "KoreVirtualCardManager.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "KoreVirtualCardManager.Module.csproj" -c Release -o /app/publish /p:UseAppHost=false /p:PublishSingleFile=false /p:SelfContained=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENV ASPNETCORE_ENVIRONMENT=Production
ENV ASPNETCORE_URLS=http://+:8080
ENTRYPOINT ["dotnet", "KoreVirtualCardManager.Module.dll"]
