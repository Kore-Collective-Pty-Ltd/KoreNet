FROM mcr.microsoft.com/dotnet/aspnet:9.0 AS base
WORKDIR /app
EXPOSE 8080
EXPOSE 50051

FROM mcr.microsoft.com/dotnet/sdk:9.0 AS build
WORKDIR /src
COPY ["KoreNation.Module/KoreNation.Module.csproj", "KoreNation.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
RUN dotnet restore "KoreNation.Module/KoreNation.Module.csproj"
COPY . .
WORKDIR "/src/KoreNation.Module"
RUN dotnet build "KoreNation.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "KoreNation.Module.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENV ASPNETCORE_ENVIRONMENT=Production
ENV ASPNETCORE_URLS=http://+:8080
ENV ORCHESTRATION_LEVEL=Military
ENV CATEGORY=infrastructure
ENTRYPOINT ["dotnet", "KoreNation.Module.dll"]
