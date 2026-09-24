FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
WORKDIR /app
EXPOSE 8080

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY ["RegulatoryGateway.Module/RegulatoryGateway.Module.csproj", "RegulatoryGateway.Module/"]
RUN dotnet restore "RegulatoryGateway.Module/RegulatoryGateway.Module.csproj"
COPY . .
WORKDIR /src/RegulatoryGateway.Module
RUN dotnet build "RegulatoryGateway.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "RegulatoryGateway.Module.csproj" -c Release -o /app/publish

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENTRYPOINT ["dotnet", "RegulatoryGateway.Module.dll"]
