FROM mcr.microsoft.com/dotnet/aspnet:9.0 AS base
WORKDIR /app
EXPOSE 8080
EXPOSE 8443

FROM mcr.microsoft.com/dotnet/sdk:9.0 AS build
WORKDIR /src

# Copy project files
COPY ["ULL.Module/ULL.Module.csproj", "ULL.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]

# Restore dependencies
RUN dotnet restore "ULL.Module/ULL.Module.csproj"

# Copy source files
COPY . .

# Build
WORKDIR "/src/ULL.Module"
RUN dotnet build "ULL.Module.csproj" -c Release -o /app/build

FROM build AS publish
WORKDIR "/src/ULL.Module"
RUN dotnet publish "ULL.Module.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENTRYPOINT ["dotnet", "ULL.Module.dll"]
