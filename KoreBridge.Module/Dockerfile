FROM mcr.microsoft.com/dotnet/aspnet:9.0 AS base
WORKDIR /app
EXPOSE 80
EXPOSE 443

FROM mcr.microsoft.com/dotnet/sdk:9.0 AS build
WORKDIR /src
COPY ["KoreBridge.Module/KoreBridge.Module.csproj", "KoreBridge.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
RUN dotnet restore "KoreBridge.Module/KoreBridge.Module.csproj"
COPY . .
WORKDIR "/src/KoreBridge.Module"
RUN dotnet build "KoreBridge.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "KoreBridge.Module.csproj" -c Release -o /app/publish --self-contained false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENTRYPOINT ["dotnet", "KoreBridge.Module.dll"]
