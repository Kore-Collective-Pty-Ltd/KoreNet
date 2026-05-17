FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
LABEL version="7.7.7"
WORKDIR /app
EXPOSE 5029

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY ["Monitoring.Module/Monitoring.Module.csproj", "Monitoring.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
RUN dotnet restore "Monitoring.Module/Monitoring.Module.csproj"
COPY . .
WORKDIR /src/Monitoring.Module
RUN dotnet build "Monitoring.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "Monitoring.Module.csproj" -c Release -o /app/publish

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENTRYPOINT ["dotnet", "Monitoring.Module.dll"]
