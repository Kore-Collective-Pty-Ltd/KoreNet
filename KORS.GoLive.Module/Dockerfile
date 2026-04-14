FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
LABEL version="7.7.7"
WORKDIR /app
EXPOSE 8080
EXPOSE 443

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY ["KORS.GoLive.Module/KORS.GoLive.Module.csproj", "KORS.GoLive.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
COPY ["LICK.Module/LICK.Module.csproj", "LICK.Module/"]
COPY ["CoreBanking.Connectors.Module/CoreBanking.Connectors.Module.csproj", "CoreBanking.Connectors.Module/"]
COPY ["MessagingRail.Adapters.Module/MessagingRail.Adapters.Module.csproj", "MessagingRail.Adapters.Module/"]
RUN dotnet restore "KORS.GoLive.Module/KORS.GoLive.Module.csproj"
COPY . .
WORKDIR "/src/KORS.GoLive.Module"
RUN dotnet build "KORS.GoLive.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "KORS.GoLive.Module.csproj" -c Release -o /app/publish

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENV ASPNETCORE_ENVIRONMENT=Production
ENV ASPNETCORE_URLS=http://+:8080
ENTRYPOINT ["dotnet", "KORS.GoLive.Module.dll"]
