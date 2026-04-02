FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
LABEL version="77.7.7"
WORKDIR /src

COPY src/Sentinel.OmniView.Console/Sentinel.OmniView.Console.csproj src/Sentinel.OmniView.Console/

RUN dotnet restore src/Sentinel.OmniView.Console/Sentinel.OmniView.Console.csproj

COPY src/ src/

RUN dotnet publish src/Sentinel.OmniView.Console/Sentinel.OmniView.Console.csproj -c Release -o /app/publish

FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS runtime
WORKDIR /app

RUN useradd --system --uid 1000 --no-create-home --shell /bin/false appuser || true

COPY --from=build /app/publish .

RUN chown -R 1000:1000 /app

USER 1000

ENV ASPNETCORE_URLS=http://+:8080
ENV ASPNETCORE_ENVIRONMENT=Production

EXPOSE 8080

ENTRYPOINT ["dotnet", "Sentinel.OmniView.Console.dll"]
