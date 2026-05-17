FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
LABEL version="7.7.10-fix"
WORKDIR /app
EXPOSE 8080

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY . .
WORKDIR /src/KoreNet.Api.Client
RUN dotnet restore "KoreNet.Api.Client.csproj"
RUN dotnet build "KoreNet.Api.Client.csproj" -c Release -o /app/build

FROM build AS publish
WORKDIR /src/KoreNet.Api.Client
RUN dotnet publish "KoreNet.Api.Client.csproj" -c Release -o /app/publish

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENTRYPOINT ["dotnet", "KoreNet.Api.Client.dll"]
