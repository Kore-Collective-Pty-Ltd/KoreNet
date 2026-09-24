FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
LABEL version="7.7.7"
WORKDIR /src
COPY ["KoreOracle.Module/KoreOracle.Module.csproj", "KoreOracle.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
RUN dotnet restore "KoreOracle.Module/KoreOracle.Module.csproj"
COPY . .
WORKDIR "/src/KoreOracle.Module"
RUN dotnet build "KoreOracle.Module.csproj" -c Release -o /app/build
RUN dotnet publish "KoreOracle.Module.csproj" -c Release -o /app/publish

FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS runtime
WORKDIR /app
COPY --from=build /app/publish .
EXPOSE 80
ENTRYPOINT ["dotnet", "KoreOracle.Module.dll"]
