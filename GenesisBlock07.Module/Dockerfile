FROM mcr.microsoft.com/dotnet/aspnet:10.0-preview AS base
WORKDIR /app
EXPOSE 8080
EXPOSE 50051

FROM mcr.microsoft.com/dotnet/sdk:10.0-preview AS build
WORKDIR /src
COPY ["GenesisBlock07.Module/GenesisBlock07.Module.csproj", "GenesisBlock07.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
RUN dotnet restore "GenesisBlock07.Module/GenesisBlock07.Module.csproj"
COPY . .
WORKDIR "/src/GenesisBlock07.Module"
RUN dotnet build "GenesisBlock07.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "GenesisBlock07.Module.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENTRYPOINT ["dotnet", "GenesisBlock07.Module.dll"]
