FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
LABEL version="7.7.7"
WORKDIR /src

COPY ["src/KoreNet.Ksscp.Sidecar/KoreNet.Ksscp.Sidecar.csproj", "src/KoreNet.Ksscp.Sidecar/"]
COPY ["src/KoreNet.Ksscp/KoreNet.Ksscp.csproj", "src/KoreNet.Ksscp/"]
RUN dotnet restore "src/KoreNet.Ksscp.Sidecar/KoreNet.Ksscp.Sidecar.csproj"

COPY src/KoreNet.Ksscp.Sidecar/ src/KoreNet.Ksscp.Sidecar/
COPY src/KoreNet.Ksscp/ src/KoreNet.Ksscp/
WORKDIR "/src/src/KoreNet.Ksscp.Sidecar"
RUN dotnet publish "KoreNet.Ksscp.Sidecar.csproj" -c Release -o /app/publish

FROM mcr.microsoft.com/dotnet/aspnet:10.0
WORKDIR /app
EXPOSE 8080
ENV ASPNETCORE_URLS=http://+:8080
COPY --from=build /app/publish .
ENTRYPOINT ["dotnet", "KoreNet.Ksscp.Sidecar.dll"]
