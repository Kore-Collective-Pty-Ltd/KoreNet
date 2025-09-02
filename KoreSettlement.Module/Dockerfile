FROM mcr.microsoft.com/dotnet/aspnet:9.0 AS base
WORKDIR /app
EXPOSE 5008

FROM mcr.microsoft.com/dotnet/sdk:9.0 AS build
WORKDIR /src
COPY ["KoreSettlement.Module/KoreSettlement.Module.csproj", "KoreSettlement.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["KoreRouter.Module/KoreRouter.Module.csproj", "KoreRouter.Module/"]
COPY ["KoreGuard.Module/KoreGuard.Module.csproj", "KoreGuard.Module/"]
RUN dotnet restore "KoreSettlement.Module/KoreSettlement.Module.csproj"
COPY . .
WORKDIR "/src/KoreSettlement.Module"
RUN dotnet build "KoreSettlement.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "KoreSettlement.Module.csproj" -c Release -o /app/publish --no-self-contained --runtime linux-x64

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENTRYPOINT ["dotnet", "KoreSettlement.Module.dll"]
