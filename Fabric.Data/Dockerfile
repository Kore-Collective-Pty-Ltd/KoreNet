FROM mcr.microsoft.com/dotnet/aspnet:9.0 AS base
WORKDIR /app
EXPOSE 5001

FROM mcr.microsoft.com/dotnet/sdk:9.0 AS build
WORKDIR /src
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
RUN dotnet restore "Fabric.Data/Fabric.Data.csproj"
COPY . .
WORKDIR "/src/Fabric.Data"
RUN dotnet build "Fabric.Data.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "Fabric.Data.csproj" -c Release -o /app/publish --no-restore --self-contained false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENTRYPOINT ["dotnet", "Fabric.Data.dll"]
