FROM mcr.microsoft.com/dotnet/aspnet:9.0 AS base
WORKDIR /app
EXPOSE 80
EXPOSE 443

FROM mcr.microsoft.com/dotnet/sdk:9.0 AS build
WORKDIR /src
COPY ["KoreRouter.Module/KoreRouter.Module.csproj", "KoreRouter.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
RUN dotnet restore "KoreRouter.Module/KoreRouter.Module.csproj"
COPY . .
WORKDIR "/src/KoreRouter.Module"
RUN dotnet build "KoreRouter.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "KoreRouter.Module.csproj" -c Release -o /app/publish --no-restore --self-contained false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENTRYPOINT ["dotnet", "KoreRouter.Module.dll"]
