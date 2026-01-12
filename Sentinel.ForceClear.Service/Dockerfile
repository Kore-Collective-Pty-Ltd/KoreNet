FROM mcr.microsoft.com/dotnet/aspnet:9.0 AS base
WORKDIR /app
EXPOSE 8443
EXPOSE 8080

FROM mcr.microsoft.com/dotnet/sdk:9.0 AS build
WORKDIR /src
COPY ["Sentinel.ForceClear.Service/Sentinel.ForceClear.Service.csproj", "Sentinel.ForceClear.Service/"]
COPY ["Sentinel.ForceClear/Sentinel.ForceClear.csproj", "Sentinel.ForceClear/"]
RUN dotnet restore "Sentinel.ForceClear.Service/Sentinel.ForceClear.Service.csproj"
COPY . .
WORKDIR "/src/Sentinel.ForceClear.Service"
RUN dotnet build "Sentinel.ForceClear.Service.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "Sentinel.ForceClear.Service.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
COPY ["Sentinel.ForceClear/TuningPacks", "TuningPacks/"]
ENTRYPOINT ["dotnet", "Sentinel.ForceClear.Service.dll"]
