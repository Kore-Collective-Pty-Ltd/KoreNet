FROM mcr.microsoft.com/dotnet/aspnet:9.0 AS base
WORKDIR /app
EXPOSE 5028

FROM mcr.microsoft.com/dotnet/sdk:9.0 AS build
WORKDIR /src
COPY ["Integrations.Module.csproj", "./"]
RUN dotnet restore "./Integrations.Module.csproj"
COPY . .
RUN dotnet build "Integrations.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "Integrations.Module.csproj" -c Release -o /app/publish

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENTRYPOINT ["dotnet", "Integrations.Module.dll"]
