FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
LABEL version="7.7.7"
WORKDIR /app
EXPOSE 8080
EXPOSE 50051

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src

COPY ["KoreS2SIBAN.Module/KoreS2SIBAN.Module.csproj", "KoreS2SIBAN.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]

RUN dotnet restore "KoreS2SIBAN.Module/KoreS2SIBAN.Module.csproj"

COPY . .

WORKDIR "/src/KoreS2SIBAN.Module"
RUN dotnet build "KoreS2SIBAN.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "KoreS2SIBAN.Module.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .

ENV ASPNETCORE_URLS=http://+:8080
ENV ASPNETCORE_ENVIRONMENT=Production

HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
  CMD curl -f http://localhost:8080/health || exit 1

ENTRYPOINT ["dotnet", "KoreS2SIBAN.Module.dll"]
