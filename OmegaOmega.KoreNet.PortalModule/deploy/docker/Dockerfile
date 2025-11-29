# Build stage
FROM mcr.microsoft.com/dotnet/sdk:9.0 AS build
WORKDIR /src

COPY ./OmegaOmega.KoreNet.sln ./
COPY ./src/OmegaOmega.KoreNet.Core/OmegaOmega.KoreNet.Core.csproj ./src/OmegaOmega.KoreNet.Core/
COPY ./src/OmegaOmega.KoreNet.Infrastructure/OmegaOmega.KoreNet.Infrastructure.csproj ./src/OmegaOmega.KoreNet.Infrastructure/
COPY ./src/OmegaOmega.KoreNet.Portal/OmegaOmega.KoreNet.Portal.csproj ./src/OmegaOmega.KoreNet.Portal/
COPY ./tests/OmegaOmega.KoreNet.Tests/OmegaOmega.KoreNet.Tests.csproj ./tests/OmegaOmega.KoreNet.Tests/

RUN dotnet restore

COPY . .
RUN dotnet publish ./src/OmegaOmega.KoreNet.Portal/OmegaOmega.KoreNet.Portal.csproj -c Release -o /app/publish

# Runtime stage
FROM mcr.microsoft.com/dotnet/aspnet:9.0 AS runtime
WORKDIR /app
EXPOSE 8080
ENV ASPNETCORE_URLS=http://+:8080

COPY --from=build /app/publish .

ENTRYPOINT ["dotnet", "OmegaOmega.KoreNet.Portal.dll"]
