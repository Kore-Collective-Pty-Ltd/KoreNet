FROM mcr.microsoft.com/dotnet/aspnet:9.0 AS base
WORKDIR /app
EXPOSE 5005

FROM mcr.microsoft.com/dotnet/sdk:9.0 AS build
WORKDIR /src
COPY ["KorePulse.Module/KorePulse.Module.csproj", "KorePulse.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
RUN dotnet restore "KorePulse.Module/KorePulse.Module.csproj"
COPY . .
WORKDIR "/src/KorePulse.Module"
RUN dotnet build "KorePulse.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "KorePulse.Module.csproj" -c Release -o /app/publish

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENTRYPOINT ["dotnet", "KorePulse.Module.dll"]
