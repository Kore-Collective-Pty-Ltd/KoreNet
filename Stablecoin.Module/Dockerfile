FROM mcr.microsoft.com/dotnet/aspnet:8.0 AS base
WORKDIR /app
EXPOSE 5006

FROM mcr.microsoft.com/dotnet/sdk:8.0 AS build
WORKDIR /src
COPY ["Stablecoin.Module/Stablecoin.Module.csproj", "Stablecoin.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
RUN dotnet restore "Stablecoin.Module/Stablecoin.Module.csproj"
COPY . .
WORKDIR "/src/Stablecoin.Module"
RUN dotnet build "Stablecoin.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "Stablecoin.Module.csproj" -c Release -o /app/publish

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENTRYPOINT ["dotnet", "Stablecoin.Module.dll"]
