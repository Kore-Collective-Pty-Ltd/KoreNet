FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
LABEL version="7.7.7"
WORKDIR /src

# Context must be the repository root: the csproj references
# ../../../../KoreNet.Common, i.e. <root>/KoreNet.Common, which a
# services/sentinel-omniview context cannot reach (CS0246 on KoreNet.*).
COPY Directory.Build.props Directory.Build.targets Directory.Packages.props NuGet.config ./
COPY KoreNet.Common/KoreNet.Common.csproj KoreNet.Common/packages.lock.json KoreNet.Common/
COPY services/sentinel-omniview/src/Sentinel.OmniView.Console/Sentinel.OmniView.Console.csproj services/sentinel-omniview/src/Sentinel.OmniView.Console/
COPY services/sentinel-omniview/src/Sentinel.OmniView.Console/packages.lock.json services/sentinel-omniview/src/Sentinel.OmniView.Console/
RUN dotnet restore services/sentinel-omniview/src/Sentinel.OmniView.Console/Sentinel.OmniView.Console.csproj

COPY KoreNet.Common/ KoreNet.Common/
COPY services/sentinel-omniview/src/ services/sentinel-omniview/src/
RUN dotnet publish services/sentinel-omniview/src/Sentinel.OmniView.Console/Sentinel.OmniView.Console.csproj -c Release -o /app/publish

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
