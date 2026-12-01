FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
LABEL version="1.0.1"
WORKDIR /src

# Restore first — csproj graph only, for layer caching.
COPY ["PaymentConfirmationFabric.Module/PaymentConfirmationFabric.Module.csproj", "PaymentConfirmationFabric.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
COPY ["RailSync.Contracts/RailSync.Contracts.csproj", "RailSync.Contracts/"]
COPY ["KoreNet.Sentinel.Contracts/KoreNet.Sentinel.Contracts.csproj", "KoreNet.Sentinel.Contracts/"]
RUN dotnet restore "PaymentConfirmationFabric.Module/PaymentConfirmationFabric.Module.csproj"

COPY . .
WORKDIR "/src/PaymentConfirmationFabric.Module"
RUN dotnet publish "PaymentConfirmationFabric.Module.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM mcr.microsoft.com/dotnet/aspnet:10.0
WORKDIR /app
EXPOSE 8080
ENV ASPNETCORE_URLS=http://+:8080
ENV ASPNETCORE_ENVIRONMENT=Production
ENV CATEGORY=financial
COPY --from=build /app/publish .
ENTRYPOINT ["dotnet", "PaymentConfirmationFabric.Module.dll"]
