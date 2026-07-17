FROM mcr.microsoft.com/dotnet/aspnet:10.0-preview AS base
WORKDIR /app
EXPOSE 8080
EXPOSE 50051

FROM mcr.microsoft.com/dotnet/sdk:10.0-preview AS build
WORKDIR /src
COPY ["MoneySupply.Module/MoneySupply.Module.csproj", "MoneySupply.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
RUN dotnet restore "MoneySupply.Module/MoneySupply.Module.csproj"
COPY . .
WORKDIR "/src/MoneySupply.Module"
RUN dotnet build "MoneySupply.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "MoneySupply.Module.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENTRYPOINT ["dotnet", "MoneySupply.Module.dll"]
