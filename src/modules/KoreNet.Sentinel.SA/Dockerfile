FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
WORKDIR /app
EXPOSE 8080

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY ["KoreNet.Sentinel.SA.Host/KoreNet.Sentinel.SA.Host.csproj", "KoreNet.Sentinel.SA.Host/"]
COPY ["KoreNet.Sentinel.SA.Core/KoreNet.Sentinel.SA.Core.csproj", "KoreNet.Sentinel.SA.Core/"]
RUN dotnet restore "KoreNet.Sentinel.SA.Host/KoreNet.Sentinel.SA.Host.csproj"
COPY . .
WORKDIR "/src/KoreNet.Sentinel.SA.Host"
RUN dotnet build "KoreNet.Sentinel.SA.Host.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "KoreNet.Sentinel.SA.Host.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENV ASPNETCORE_ENVIRONMENT=Production
ENV ASPNETCORE_URLS=http://+:8080
ENTRYPOINT ["dotnet", "KoreNet.Sentinel.SA.Host.dll"]
