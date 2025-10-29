FROM mcr.microsoft.com/dotnet/aspnet:9.0 AS base
WORKDIR /app
EXPOSE 8080
EXPOSE 50051

FROM mcr.microsoft.com/dotnet/sdk:9.0 AS build
WORKDIR /src
COPY ["LICKSovereign.Module/LICKSovereign.Module.csproj", "LICKSovereign.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
RUN dotnet restore "LICKSovereign.Module/LICKSovereign.Module.csproj"
COPY . .
WORKDIR "/src/LICKSovereign.Module"
RUN dotnet build "LICKSovereign.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "LICKSovereign.Module.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENV ASPNETCORE_ENVIRONMENT=Production
ENV ASPNETCORE_URLS=http://+:8080
ENV ORCHESTRATION_LEVEL=Military
ENV CATEGORY=sovereign
ENTRYPOINT ["dotnet", "LICKSovereign.Module.dll"]
