FROM mcr.microsoft.com/dotnet/aspnet:9.0 AS base
WORKDIR /app
EXPOSE 5020

FROM mcr.microsoft.com/dotnet/sdk:9.0 AS build
WORKDIR /src
COPY ["KoreVault.Master/KoreVault.Master.csproj", "KoreVault.Master/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
RUN dotnet restore "KoreVault.Master/KoreVault.Master.csproj"
COPY . .
WORKDIR "/src/KoreVault.Master"
RUN dotnet build "KoreVault.Master.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "KoreVault.Master.csproj" -c Release -o /app/publish

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENTRYPOINT ["dotnet", "KoreVault.Master.dll"]
