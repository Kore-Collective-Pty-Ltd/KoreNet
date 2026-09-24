FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
LABEL version="7.7.7"
WORKDIR /app
EXPOSE 8080
EXPOSE 50051

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY ["Enterprise.Orchestration.Module/Enterprise.Orchestration.Module.csproj", "Enterprise.Orchestration.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
RUN dotnet restore "Enterprise.Orchestration.Module/Enterprise.Orchestration.Module.csproj"
COPY . .
WORKDIR "/src/Enterprise.Orchestration.Module"
RUN dotnet build "Enterprise.Orchestration.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "Enterprise.Orchestration.Module.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENV ASPNETCORE_ENVIRONMENT=Production
ENV ASPNETCORE_URLS=http://+:8080
ENV ORCHESTRATION_LEVEL=Military
ENV CATEGORY=orchestration
ENTRYPOINT ["dotnet", "Enterprise.Orchestration.Module.dll"]
