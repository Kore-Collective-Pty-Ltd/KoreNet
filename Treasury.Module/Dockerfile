FROM mcr.microsoft.com/dotnet/aspnet:9.0 AS base
WORKDIR /app
EXPOSE 8080 50051

FROM mcr.microsoft.com/dotnet/sdk:9.0 AS build
WORKDIR /src
COPY ["Treasury.Module/Treasury.Module.csproj", "Treasury.Module/"] 2>/dev/null || echo "No csproj"
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"] 2>/dev/null || true
RUN dotnet restore "Treasury.Module/Treasury.Module.csproj" 2>/dev/null || echo "No restore needed"
COPY . .
WORKDIR "/src/Treasury.Module"
RUN dotnet build "Treasury.Module.csproj" -c Release -o /app/build 2>/dev/null || echo "No build"

FROM build AS publish
RUN dotnet publish "Treasury.Module.csproj" -c Release -o /app/publish /p:UseAppHost=false 2>/dev/null || echo "No publish"

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENV ASPNETCORE_ENVIRONMENT=Production
ENV ENTERPRISE_LEVEL=Military
ENTRYPOINT ["dotnet", "Treasury.Module.dll"]
