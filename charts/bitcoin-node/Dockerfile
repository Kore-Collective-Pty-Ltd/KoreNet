FROM mcr.microsoft.com/dotnet/sdk:9.0 AS build
WORKDIR /src
COPY ["BitcoinService.Module/BitcoinService.Module.csproj", "BitcoinService.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
RUN dotnet restore "BitcoinService.Module/BitcoinService.Module.csproj"
COPY . .
WORKDIR "/src/BitcoinService.Module"
RUN dotnet build "BitcoinService.Module.csproj" -c Release -o /app/build
RUN dotnet publish "BitcoinService.Module.csproj" -c Release -o /app/publish

FROM mcr.microsoft.com/dotnet/aspnet:9.0 AS runtime
WORKDIR /app
COPY --from=build /app/publish .
EXPOSE 80
ENTRYPOINT ["dotnet", "BitcoinService.Module.dll"]
