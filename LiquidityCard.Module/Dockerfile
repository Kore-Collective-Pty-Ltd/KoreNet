FROM mcr.microsoft.com/dotnet/aspnet:9.0 AS base
WORKDIR /app
EXPOSE 8080
EXPOSE 8443

FROM mcr.microsoft.com/dotnet/sdk:9.0 AS build
WORKDIR /src

# Copy project files
COPY ["LiquidityCard.Module/LiquidityCard.Module.csproj", "LiquidityCard.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]

# Restore dependencies
RUN dotnet restore "LiquidityCard.Module/LiquidityCard.Module.csproj"

# Copy source files
COPY . .

# Build
WORKDIR "/src/LiquidityCard.Module"
RUN dotnet build "LiquidityCard.Module.csproj" -c Release -o /app/build

FROM build AS publish
WORKDIR "/src/LiquidityCard.Module"
RUN dotnet publish "LiquidityCard.Module.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENTRYPOINT ["dotnet", "LiquidityCard.Module.dll"]
