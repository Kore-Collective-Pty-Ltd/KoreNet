FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
WORKDIR /app
EXPOSE 8080
EXPOSE 50051

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY ["Directory.Build.props", "./"]
COPY ["Directory.Build.targets", "./"]
COPY ["GSSC.Module/GSSC.Module.csproj", "GSSC.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
COPY ["src/KoreNet.Messaging/KoreNet.Messaging.csproj", "src/KoreNet.Messaging/"]
COPY ["RailSync.Contracts/RailSync.Contracts.csproj", "RailSync.Contracts/"]
RUN dotnet restore "GSSC.Module/GSSC.Module.csproj"
COPY GSSC.Module/ GSSC.Module/
COPY Common.Fabric/ Common.Fabric/
COPY Fabric.Data/ Fabric.Data/
COPY KoreNet.Common/ KoreNet.Common/
COPY src/KoreNet.Messaging/ src/KoreNet.Messaging/
COPY RailSync.Contracts/ RailSync.Contracts/
WORKDIR "/src/GSSC.Module"
RUN dotnet build "GSSC.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "GSSC.Module.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENV ASPNETCORE_URLS=http://+:8080
ENV ASPNETCORE_ENVIRONMENT=Production
ENTRYPOINT ["dotnet", "GSSC.Module.dll"]
