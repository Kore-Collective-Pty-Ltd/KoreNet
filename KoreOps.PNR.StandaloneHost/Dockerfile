FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
WORKDIR /app
EXPOSE 8080
ENV ASPNETCORE_URLS=http://+:8080

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY ["KoreOps.PNR.StandaloneHost/KoreOps.PNR.StandaloneHost.csproj", "KoreOps.PNR.StandaloneHost/"]
COPY ["KoreOps.PNR.Module/KoreOps.PNR.Module.csproj", "KoreOps.PNR.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
RUN dotnet restore "KoreOps.PNR.StandaloneHost/KoreOps.PNR.StandaloneHost.csproj"
COPY . .
WORKDIR "/src/KoreOps.PNR.StandaloneHost"
RUN dotnet publish "KoreOps.PNR.StandaloneHost.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=build /app/publish .
ENTRYPOINT ["dotnet", "KoreOps.PNR.StandaloneHost.dll"]
