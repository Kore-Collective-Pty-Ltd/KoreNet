FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
WORKDIR /app

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY ["Sentinel.ForceClear.Engine/Sentinel.ForceClear.Engine.csproj", "Sentinel.ForceClear.Engine/"]
COPY ["Sentinel.ForceClear/Sentinel.ForceClear.csproj", "Sentinel.ForceClear/"]
RUN dotnet restore "Sentinel.ForceClear.Engine/Sentinel.ForceClear.Engine.csproj"
COPY . .
WORKDIR "/src/Sentinel.ForceClear.Engine"
RUN dotnet build "Sentinel.ForceClear.Engine.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "Sentinel.ForceClear.Engine.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
COPY ["Sentinel.ForceClear/TuningPacks", "TuningPacks/"]
ENTRYPOINT ["dotnet", "Sentinel.ForceClear.Engine.dll"]
