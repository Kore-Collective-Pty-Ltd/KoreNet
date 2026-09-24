FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
WORKDIR /app
EXPOSE 8080
EXPOSE 50051

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src

COPY ["src/KoreNet.Sentinel/KoreNet.Sentinel.csproj", "src/KoreNet.Sentinel/"]

RUN dotnet restore "src/KoreNet.Sentinel/KoreNet.Sentinel.csproj"

COPY ["src/KoreNet.Sentinel/", "src/KoreNet.Sentinel/"]
WORKDIR "/src/src/KoreNet.Sentinel"
RUN dotnet build "KoreNet.Sentinel.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "KoreNet.Sentinel.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .

ENV ASPNETCORE_URLS=http://+:8080
ENV ASPNETCORE_ENVIRONMENT=Production

ENTRYPOINT ["dotnet", "KoreNet.Sentinel.dll"]
