FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
LABEL version="77.7.7"
WORKDIR /app
EXPOSE 8080
EXPOSE 50051
EXPOSE 8443
EXPOSE 9090

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY ["UniversalBridges.Service/UniversalBridges.Service.csproj", "UniversalBridges.Service/"]
RUN dotnet restore "UniversalBridges.Service/UniversalBridges.Service.csproj"
COPY UniversalBridges.Service/ UniversalBridges.Service/
WORKDIR "/src/UniversalBridges.Service"
RUN dotnet build "UniversalBridges.Service.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "UniversalBridges.Service.csproj" -c Release -o /app/publish

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENTRYPOINT ["dotnet", "UniversalBridges.Service.dll"]
