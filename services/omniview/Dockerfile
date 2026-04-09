FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
LABEL version="77.7.7"
WORKDIR /src

COPY src/OmniView.Core/OmniView.Core.csproj src/OmniView.Core/
COPY src/OmniView.Krpt/OmniView.Krpt.csproj src/OmniView.Krpt/
COPY src/OmniView.Api/OmniView.Api.csproj src/OmniView.Api/

RUN dotnet restore src/OmniView.Api/OmniView.Api.csproj

COPY src/ src/

RUN dotnet publish src/OmniView.Api/OmniView.Api.csproj -c Release -o /app/publish

FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS runtime
WORKDIR /app

RUN adduser --disabled-password --gecos "" --uid 1000 appuser

COPY --from=build /app/publish .

RUN chown -R appuser:appuser /app

USER appuser

ENV ASPNETCORE_URLS=http://+:8080
ENV ASPNETCORE_ENVIRONMENT=Production

EXPOSE 8080

ENTRYPOINT ["dotnet", "OmniView.Api.dll"]
