FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
LABEL version="7.7.7"
WORKDIR /app
EXPOSE 80
EXPOSE 443
EXPOSE 50051

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY ["KoreVault.CreditReconciliation/KoreVault.CreditReconciliation.csproj", "KoreVault.CreditReconciliation/"]
RUN dotnet restore "KoreVault.CreditReconciliation/KoreVault.CreditReconciliation.csproj"
COPY . .
WORKDIR /src/KoreVault.CreditReconciliation
RUN dotnet build "KoreVault.CreditReconciliation.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "KoreVault.CreditReconciliation.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .

# Create logs directory
RUN mkdir -p /app/logs && chmod 777 /app/logs

# Set environment variables
ENV ASPNETCORE_URLS=http://+:8080
ENV ASPNETCORE_ENVIRONMENT=Production

ENTRYPOINT ["dotnet", "KoreVault.CreditReconciliation.dll"]
