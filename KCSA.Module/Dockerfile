FROM mcr.microsoft.com/dotnet/aspnet:9.0 AS base
WORKDIR /app
EXPOSE 8080
EXPOSE 8443

FROM mcr.microsoft.com/dotnet/sdk:9.0 AS build
WORKDIR /src

# Copy project files
COPY ["KCSA.Module/KCSA.Module.csproj", "KCSA.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]

# Restore dependencies
RUN dotnet restore "KCSA.Module/KCSA.Module.csproj"

# Copy source files
COPY . .

# Build
WORKDIR "/src/KCSA.Module"
RUN dotnet build "KCSA.Module.csproj" -c Release -o /app/build

FROM build AS publish
WORKDIR "/src/KCSA.Module"
RUN dotnet publish "KCSA.Module.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENTRYPOINT ["dotnet", "KCSA.Module.dll"]
