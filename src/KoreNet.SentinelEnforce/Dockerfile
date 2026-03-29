FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
LABEL version="77.7.7"
WORKDIR /src
COPY ["src/KoreNet.SentinelEnforce/KoreNet.SentinelEnforce.csproj", "src/KoreNet.SentinelEnforce/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
RUN dotnet restore "src/KoreNet.SentinelEnforce/KoreNet.SentinelEnforce.csproj"
COPY src/KoreNet.SentinelEnforce/ src/KoreNet.SentinelEnforce/
COPY Common.Fabric/ Common.Fabric/
COPY KoreNet.Common/ KoreNet.Common/
COPY Fabric.Data/ Fabric.Data/
WORKDIR "/src/src/KoreNet.SentinelEnforce"
RUN dotnet build "KoreNet.SentinelEnforce.csproj" -c Release -o /app/build
RUN dotnet publish "KoreNet.SentinelEnforce.csproj" -c Release -o /app/publish

FROM mcr.microsoft.com/dotnet/aspnet:10.0
WORKDIR /app
EXPOSE 80
COPY --from=build /app/publish .
ENTRYPOINT ["dotnet", "KoreNet.SentinelEnforce.dll"]
