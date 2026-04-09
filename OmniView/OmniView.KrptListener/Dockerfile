FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
LABEL version="77.7.7"
WORKDIR /app

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src

COPY ["OmniView.KrptListener/OmniView.KrptListener.csproj", "OmniView.KrptListener/"]
COPY ["OmniView.Core/OmniView.Core.csproj", "OmniView.Core/"]
COPY ["OmniView.Ingestion/OmniView.Ingestion.csproj", "OmniView.Ingestion/"]
COPY ["OmniView.Reporting/OmniView.Reporting.csproj", "OmniView.Reporting/"]

RUN dotnet restore "OmniView.KrptListener/OmniView.KrptListener.csproj"

COPY . .
WORKDIR "/src/OmniView.KrptListener"
RUN dotnet build "OmniView.KrptListener.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "OmniView.KrptListener.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .

ENV ASPNETCORE_URLS=http://+:8080
ENV DOTNET_RUNNING_IN_CONTAINER=true

EXPOSE 8080

ENTRYPOINT ["dotnet", "OmniView.KrptListener.dll"]
