FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
LABEL version="1.0.1"
WORKDIR /src

# Restore and publish with the same SDK, repository policy and project lock files.
COPY global.json Directory.Build.props Directory.Build.targets Directory.Packages.props ./
COPY PaymentConfirmationFabric.Module/ PaymentConfirmationFabric.Module/
COPY Common.Fabric/ Common.Fabric/
COPY Fabric.Data/ Fabric.Data/
COPY KoreNet.Common/ KoreNet.Common/
COPY RailSync.Contracts/ RailSync.Contracts/
COPY KoreNet.Sentinel.Contracts/ KoreNet.Sentinel.Contracts/
WORKDIR /src/PaymentConfirmationFabric.Module
RUN dotnet restore "PaymentConfirmationFabric.Module.csproj" -p:Configuration=Release
RUN dotnet publish "PaymentConfirmationFabric.Module.csproj" -c Release --no-restore -o /app/publish /p:UseAppHost=false

FROM mcr.microsoft.com/dotnet/aspnet:10.0
WORKDIR /app
EXPOSE 8080
ENV ASPNETCORE_URLS=http://+:8080
ENV ASPNETCORE_ENVIRONMENT=Production
ENV CATEGORY=financial
COPY --from=build /app/publish .
ENTRYPOINT ["dotnet", "PaymentConfirmationFabric.Module.dll"]
