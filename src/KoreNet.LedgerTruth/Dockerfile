FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
LABEL version="7.7.7"
WORKDIR /src

# LedgerTruth is the composition root for all three genesis phases, so the module
# projects it references must be present or restore cannot resolve them.
COPY ["src/KoreNet.LedgerTruth/KoreNet.LedgerTruth.csproj", "src/KoreNet.LedgerTruth/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
COPY ["RailSync.Module/RailSync.Module.csproj", "RailSync.Module/"]
COPY ["src/KoreNet.Messaging/KoreNet.Messaging.csproj", "src/KoreNet.Messaging/"]
COPY ["src/KoreNet.Config/KoreNet.Config.csproj", "src/KoreNet.Config/"]
COPY ["src/KoreNet.Persistence.SqlServer/KoreNet.Persistence.SqlServer.csproj", "src/KoreNet.Persistence.SqlServer/"]
COPY ["src/modules/", "src/modules/"]
RUN dotnet restore "src/KoreNet.LedgerTruth/KoreNet.LedgerTruth.csproj"

COPY src/ src/
COPY Common.Fabric/ Common.Fabric/
COPY KoreNet.Common/ KoreNet.Common/
COPY Fabric.Data/ Fabric.Data/
COPY RailSync.Module/ RailSync.Module/
WORKDIR "/src/src/KoreNet.LedgerTruth"
RUN dotnet publish "KoreNet.LedgerTruth.csproj" -c Release -o /app/publish

FROM mcr.microsoft.com/dotnet/aspnet:10.0
WORKDIR /app
EXPOSE 8080
ENV ASPNETCORE_URLS=http://+:8080
COPY --from=build /app/publish .
ENTRYPOINT ["dotnet", "KoreNet.LedgerTruth.dll"]
