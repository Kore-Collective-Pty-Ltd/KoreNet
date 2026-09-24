FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
LABEL version="7.7.7"
WORKDIR /app
EXPOSE 8080

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY . .
RUN dotnet restore "CorridorManagement.Module/CorridorManagement.Module.csproj"
WORKDIR "/src/CorridorManagement.Module"
RUN dotnet build "CorridorManagement.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "CorridorManagement.Module.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENV ASPNETCORE_ENVIRONMENT=Production
ENV ASPNETCORE_URLS=http://+:8080
ENTRYPOINT ["dotnet", "CorridorManagement.Module.dll"]
