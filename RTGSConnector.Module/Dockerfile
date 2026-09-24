FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
LABEL version="7.7.7"
WORKDIR /app
EXPOSE 8080

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src

COPY ["RTGSConnector.Module/RTGSConnector.Module.csproj", "RTGSConnector.Module/"]
RUN dotnet restore "RTGSConnector.Module/RTGSConnector.Module.csproj"

COPY RTGSConnector.Module/ RTGSConnector.Module/

WORKDIR "/src/RTGSConnector.Module"
RUN dotnet publish "RTGSConnector.Module.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=build /app/publish .

ENV ASPNETCORE_URLS=http://+:8080
ENV SERVICE_NAME=rtgs-connector
ENV RTGS_MODE=production

ENTRYPOINT ["dotnet", "RTGSConnector.Module.dll"]
