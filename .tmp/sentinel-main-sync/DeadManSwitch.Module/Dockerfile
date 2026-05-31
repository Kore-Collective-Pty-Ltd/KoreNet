FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
WORKDIR /app
EXPOSE 8080

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY ["DeadManSwitch.Module/DeadManSwitch.Module.csproj", "DeadManSwitch.Module/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
COPY ["RailSync.Module/RailSync.Module.csproj", "RailSync.Module/"]
COPY ["src/KoreNet.Messaging/KoreNet.Messaging.csproj", "src/KoreNet.Messaging/"]
RUN dotnet restore "DeadManSwitch.Module/DeadManSwitch.Module.csproj"
COPY . .
WORKDIR "/src/DeadManSwitch.Module"
RUN dotnet build "DeadManSwitch.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "DeadManSwitch.Module.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENV ASPNETCORE_ENVIRONMENT=Production
ENV ASPNETCORE_URLS=http://+:8080
ENTRYPOINT ["dotnet", "DeadManSwitch.Module.dll"]
