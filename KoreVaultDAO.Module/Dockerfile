FROM mcr.microsoft.com/dotnet/aspnet:9.0 AS base
WORKDIR /app
EXPOSE 5021

FROM mcr.microsoft.com/dotnet/sdk:9.0 AS build
WORKDIR /src
COPY ["KoreVaultDAO.Module/KoreVaultDAO.Module.csproj", "KoreVaultDAO.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
RUN dotnet restore "KoreVaultDAO.Module/KoreVaultDAO.Module.csproj"
COPY . .
WORKDIR "/src/KoreVaultDAO.Module"
RUN dotnet build "KoreVaultDAO.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "KoreVaultDAO.Module.csproj" -c Release -o /app/publish

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENTRYPOINT ["dotnet", "KoreVaultDAO.Module.dll"]
