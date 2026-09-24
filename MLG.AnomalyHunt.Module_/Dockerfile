FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
WORKDIR /app
EXPOSE 8080

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY ["MLG.AnomalyHunt.Module/MLG.AnomalyHunt.Module.csproj", "MLG.AnomalyHunt.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
COPY ["LICK.Module/LICK.Module.csproj", "LICK.Module/"]
RUN dotnet restore "MLG.AnomalyHunt.Module/MLG.AnomalyHunt.Module.csproj"
COPY . .
WORKDIR "/src/MLG.AnomalyHunt.Module"
RUN dotnet build "MLG.AnomalyHunt.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "MLG.AnomalyHunt.Module.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends libgssapi-krb5-2 && rm -rf /var/lib/apt/lists/*
COPY --from=publish /app/publish .
ENV ASPNETCORE_ENVIRONMENT=Production
ENV ASPNETCORE_URLS=http://+:8080
ENTRYPOINT ["dotnet", "MLG.AnomalyHunt.Module.dll"]
