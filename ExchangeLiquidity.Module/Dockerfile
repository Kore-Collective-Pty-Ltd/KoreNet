FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
WORKDIR /app
EXPOSE 8080
EXPOSE 50051

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY ["ExchangeLiquidity.Module/ExchangeLiquidity.Module.csproj", "ExchangeLiquidity.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
COPY ["RailSync.Contracts/RailSync.Contracts.csproj", "RailSync.Contracts/"]
COPY ["Directory.Build.props", "Directory.Build.targets", "Directory.Packages.props", "NuGet.config", "global.json", "./"]
RUN dotnet restore "ExchangeLiquidity.Module/ExchangeLiquidity.Module.csproj"
COPY . .
WORKDIR "/src/ExchangeLiquidity.Module"
RUN dotnet build "ExchangeLiquidity.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "ExchangeLiquidity.Module.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENTRYPOINT ["dotnet", "ExchangeLiquidity.Module.dll"]
