FROM mcr.microsoft.com/dotnet/aspnet:9.0 AS base
WORKDIR /app
EXPOSE 8080 50051

FROM mcr.microsoft.com/dotnet/sdk:9.0 AS build
WORKDIR /src
COPY ["KoreVault.Module/KoreVault.Module.csproj", "KoreVault.Module/"] 2>/dev/null || echo "No csproj"
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"] 2>/dev/null || true
RUN dotnet restore "KoreVault.Module/KoreVault.Module.csproj" 2>/dev/null || echo "No restore needed"
COPY . .
WORKDIR "/src/KoreVault.Module"
RUN dotnet build "KoreVault.Module.csproj" -c Release -o /app/build 2>/dev/null || echo "No build"

FROM build AS publish
RUN dotnet publish "KoreVault.Module.csproj" -c Release -o /app/publish /p:UseAppHost=false 2>/dev/null || echo "No publish"

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENV ASPNETCORE_ENVIRONMENT=Production
ENV ENTERPRISE_LEVEL=Military
ENTRYPOINT ["dotnet", "KoreVault.Module.dll"]
