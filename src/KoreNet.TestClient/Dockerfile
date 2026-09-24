FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
LABEL version="7.7.7"
WORKDIR /app
EXPOSE 80 443 50051

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY . .
RUN dotnet restore "src/KoreNet.TestClient/KoreNet.TestClient.csproj"
RUN dotnet build "src/KoreNet.TestClient/KoreNet.TestClient.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "src/KoreNet.TestClient/KoreNet.TestClient.csproj" -c Release -o /app/publish

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENTRYPOINT ["dotnet", "KoreNet.TestClient.dll"]
