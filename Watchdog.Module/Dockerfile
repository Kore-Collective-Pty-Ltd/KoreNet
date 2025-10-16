FROM mcr.microsoft.com/dotnet/aspnet:9.0 AS base
WORKDIR /app
EXPOSE 5021

FROM mcr.microsoft.com/dotnet/sdk:9.0 AS build
WORKDIR /src
COPY ["Watchdog.Module.csproj", "./"]
RUN dotnet restore "./Watchdog.Module.csproj"
COPY . .
WORKDIR "/src"
RUN dotnet build "Watchdog.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "Watchdog.Module.csproj" -c Release -o /app/publish

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENTRYPOINT ["dotnet", "Watchdog.Module.dll"]
