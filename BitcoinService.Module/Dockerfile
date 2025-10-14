FROM mcr.microsoft.com/dotnet/aspnet:9.0 AS base
WORKDIR /app
EXPOSE 8080
EXPOSE 50051

FROM mcr.microsoft.com/dotnet/sdk:9.0 AS build
WORKDIR /src
COPY ["BitcoinService.Module/BitcoinService.Module.csproj", "BitcoinService.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
RUN dotnet restore "BitcoinService.Module/BitcoinService.Module.csproj"
COPY . .
WORKDIR "/src/BitcoinService.Module"
RUN dotnet build "BitcoinService.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "BitcoinService.Module.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENV ASPNETCORE_ENVIRONMENT=Production
ENV ASPNETCORE_URLS=http://+:8080
ENV ORCHESTRATION_LEVEL=Military
ENV CATEGORY=blockchain
ENTRYPOINT ["dotnet", "BitcoinService.Module.dll"]
