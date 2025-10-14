FROM mcr.microsoft.com/dotnet/aspnet:9.0 AS base
WORKDIR /app
EXPOSE 8080
EXPOSE 50051

FROM mcr.microsoft.com/dotnet/sdk:9.0 AS build
WORKDIR /src

# Copy project files
COPY ["KoreVaultDAO.Module/KoreVaultDAO.Module.csproj", "KoreVaultDAO.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]

# Restore dependencies
RUN dotnet restore "KoreVaultDAO.Module/KoreVaultDAO.Module.csproj"

# Copy source files
COPY . .

# Build
WORKDIR "/src/KoreVaultDAO.Module"
RUN dotnet build "KoreVaultDAO.Module.csproj" -c Release -o /app/build

FROM build AS publish
WORKDIR "/src/KoreVaultDAO.Module"
RUN dotnet publish "KoreVaultDAO.Module.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENTRYPOINT ["dotnet", "KoreVaultDAO.Module.dll"]
