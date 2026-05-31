FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
LABEL version="7.7.7"
WORKDIR /app
EXPOSE 5021

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY ["Watchdog.Module/Watchdog.Module.csproj", "Watchdog.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
RUN dotnet restore "Watchdog.Module/Watchdog.Module.csproj"
COPY . .
WORKDIR "/src/Watchdog.Module"
RUN dotnet build "Watchdog.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "Watchdog.Module.csproj" -c Release -o /app/publish

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENTRYPOINT ["dotnet", "Watchdog.Module.dll"]
