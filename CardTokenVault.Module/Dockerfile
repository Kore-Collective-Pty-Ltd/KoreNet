FROM mcr.microsoft.com/dotnet/aspnet:9.0 AS base
WORKDIR /app
EXPOSE 8080
EXPOSE 8443

FROM mcr.microsoft.com/dotnet/sdk:9.0 AS build
WORKDIR /src

# Copy project files
COPY ["CardTokenVault.Module/CardTokenVault.Module.csproj", "CardTokenVault.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]

# Restore dependencies
RUN dotnet restore "CardTokenVault.Module/CardTokenVault.Module.csproj"

# Copy source files
COPY . .

# Build
WORKDIR "/src/CardTokenVault.Module"
RUN dotnet build "CardTokenVault.Module.csproj" -c Release -o /app/build

FROM build AS publish
WORKDIR "/src/CardTokenVault.Module"
RUN dotnet publish "CardTokenVault.Module.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENTRYPOINT ["dotnet", "CardTokenVault.Module.dll"]
