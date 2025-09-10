FROM mcr.microsoft.com/dotnet/sdk:9.0 AS build
WORKDIR /src
COPY ["KoreBridge.Module/KoreBridge.Module.csproj", "KoreBridge.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
RUN dotnet restore "KoreBridge.Module/KoreBridge.Module.csproj"
COPY . .
WORKDIR "/src/KoreBridge.Module"
RUN dotnet build "KoreBridge.Module.csproj" -c Release -o /app/build
RUN dotnet publish "KoreBridge.Module.csproj" -c Release -o /app/publish

FROM mcr.microsoft.com/dotnet/aspnet:9.0 AS runtime
WORKDIR /app
COPY --from=build /app/publish .
EXPOSE 80
ENTRYPOINT ["dotnet", "KoreBridge.Module.dll"]
