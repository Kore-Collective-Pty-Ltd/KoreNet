FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
LABEL version="77.7.7"
WORKDIR /app
EXPOSE 8080

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY ["PaymentDiagnostics.Module/PaymentDiagnostics.Module.csproj", "PaymentDiagnostics.Module/"]
RUN dotnet restore "PaymentDiagnostics.Module/PaymentDiagnostics.Module.csproj"
COPY . .
WORKDIR "/src/PaymentDiagnostics.Module"
RUN dotnet build "PaymentDiagnostics.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "PaymentDiagnostics.Module.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENV ASPNETCORE_ENVIRONMENT=Production
ENV ASPNETCORE_URLS=http://+:8080
ENV ORCHESTRATION_LEVEL=Military
ENV BLOCKCHAIN_MODE=PRODUCTION
ENTRYPOINT ["dotnet", "PaymentDiagnostics.Module.dll"]
