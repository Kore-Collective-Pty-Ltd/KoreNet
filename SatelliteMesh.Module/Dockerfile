FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
LABEL version="7.7.7"
WORKDIR /app
EXPOSE 8080

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY . .
RUN dotnet restore "SatelliteMesh.Module/SatelliteMesh.Module.csproj"
WORKDIR "/src/SatelliteMesh.Module"
RUN dotnet build "SatelliteMesh.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "SatelliteMesh.Module.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENV ASPNETCORE_ENVIRONMENT=Production
ENV ASPNETCORE_URLS=http://+:8080
ENTRYPOINT ["dotnet", "SatelliteMesh.Module.dll"]
