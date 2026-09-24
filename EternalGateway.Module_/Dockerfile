FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
WORKDIR /app
EXPOSE 8080
USER app

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
ARG BUILD_CONFIGURATION=Release
WORKDIR /src
COPY ["EternalGateway.Module/EternalGateway.Module.csproj", "EternalGateway.Module/"]
RUN dotnet restore "EternalGateway.Module/EternalGateway.Module.csproj"
COPY . .
WORKDIR "/src/EternalGateway.Module"
RUN dotnet build "EternalGateway.Module.csproj" -c Release -o /app/build

FROM build AS publish
ARG BUILD_CONFIGURATION=Release
RUN dotnet publish "EternalGateway.Module.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENTRYPOINT ["dotnet", "EternalGateway.Module.dll"]
