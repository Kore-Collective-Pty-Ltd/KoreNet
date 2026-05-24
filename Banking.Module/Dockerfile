FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
LABEL version="7.7.7"
WORKDIR /app
EXPOSE 8080
EXPOSE 50051
USER app

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY ["Banking.Module/Banking.Module.csproj", "Banking.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
RUN dotnet restore "Banking.Module/Banking.Module.csproj"
COPY . .
WORKDIR "/src/Banking.Module"
RUN dotnet build "Banking.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "Banking.Module.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENV ASPNETCORE_ENVIRONMENT=Production
ENV ASPNETCORE_URLS=http://+:8080
ENV ORCHESTRATION_LEVEL=Military
ENV NO_STUBS=true
ENV PRODUCTION_MODE=true
ENTRYPOINT ["dotnet", "Banking.Module.dll"]
