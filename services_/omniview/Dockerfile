FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
LABEL version="7.7.7"
WORKDIR /src

COPY services/omniview/src/OmniView.Core/OmniView.Core.csproj services/omniview/src/OmniView.Core/
COPY services/omniview/src/OmniView.Krpt/OmniView.Krpt.csproj services/omniview/src/OmniView.Krpt/
COPY services/omniview/src/OmniView.Api/OmniView.Api.csproj services/omniview/src/OmniView.Api/

RUN dotnet restore services/omniview/src/OmniView.Api/OmniView.Api.csproj

COPY services/omniview/src/ services/omniview/src/

RUN dotnet publish services/omniview/src/OmniView.Api/OmniView.Api.csproj -c Release -o /app/publish

FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS runtime
WORKDIR /app

COPY --from=build /app/publish .

RUN chown -R 1000:0 /app

USER 1000

ENV ASPNETCORE_URLS=http://+:8080
ENV ASPNETCORE_ENVIRONMENT=Production

EXPOSE 8080

ENTRYPOINT ["dotnet", "OmniView.Api.dll"]
