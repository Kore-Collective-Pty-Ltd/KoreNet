FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
WORKDIR /app
EXPOSE 8080
EXPOSE 50051

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src

COPY ["KoreNet.Sovereign.Core/KoreNet.Sovereign.Core.csproj", "KoreNet.Sovereign.Core/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
COPY ["KoreNet.Ledger.Core/KoreNet.Ledger.Core.csproj", "KoreNet.Ledger.Core/"]

RUN dotnet restore "KoreNet.Sovereign.Core/KoreNet.Sovereign.Core.csproj"

COPY . .
WORKDIR "/src/KoreNet.Sovereign.Core"
RUN dotnet build "KoreNet.Sovereign.Core.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "KoreNet.Sovereign.Core.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .

ENV ASPNETCORE_URLS=http://+:8080
ENV ASPNETCORE_ENVIRONMENT=Production

HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:8080/health || exit 1

ENTRYPOINT ["dotnet", "KoreNet.Sovereign.Core.dll"]
