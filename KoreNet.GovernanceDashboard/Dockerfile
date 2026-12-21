# GENERATED Dockerfile — produced by remediate_estate_gaps.py
# Review entrypoint, ports and secrets before any deployment.
FROM mcr.microsoft.com/dotnet/sdk:8.0 AS build
WORKDIR /src
COPY . .
RUN dotnet publish "KoreNet.GovernanceDashboard.csproj" -c Release -o /app/publish
FROM mcr.microsoft.com/dotnet/aspnet:8.0
WORKDIR /app
COPY --from=build /app/publish .
ENTRYPOINT ["dotnet", "KoreNet.GovernanceDashboard.dll"]
