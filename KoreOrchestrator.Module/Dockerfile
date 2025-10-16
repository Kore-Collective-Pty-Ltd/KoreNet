FROM mcr.microsoft.com/dotnet/aspnet:9.0 AS base
WORKDIR /app
EXPOSE 5033

FROM mcr.microsoft.com/dotnet/sdk:9.0 AS build
WORKDIR /src
COPY ["KoreOrchestrator.Module.csproj", "./"]
RUN dotnet restore "./KoreOrchestrator.Module.csproj"
COPY . .
RUN dotnet build "KoreOrchestrator.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "KoreOrchestrator.Module.csproj" -c Release -o /app/publish

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENTRYPOINT ["dotnet", "KoreOrchestrator.Module.dll"]
