FROM mcr.microsoft.com/dotnet/aspnet:9.0 AS base
WORKDIR /app
EXPOSE 80
EXPOSE 443
EXPOSE 50051

FROM mcr.microsoft.com/dotnet/sdk:9.0 AS build
WORKDIR /src
COPY ["FX.Module/FX.Module.csproj", "FX.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
RUN dotnet restore "FX.Module/FX.Module.csproj"
COPY . .
WORKDIR "/src/FX.Module"
RUN dotnet build "FX.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "FX.Module.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENTRYPOINT ["dotnet", "FX.Module.dll"]
