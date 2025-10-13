FROM mcr.microsoft.com/dotnet/aspnet:9.0 AS base
WORKDIR /app
EXPOSE 5004

FROM mcr.microsoft.com/dotnet/sdk:9.0 AS build
WORKDIR /src
COPY ["LICK.Module/LICK.Module.csproj", "LICK.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
RUN dotnet restore "LICK.Module/LICK.Module.csproj"
COPY . .
WORKDIR "/src/LICK.Module"
RUN dotnet build "LICK.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "LICK.Module.csproj" -c Release -o /app/publish

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENTRYPOINT ["dotnet", "LICK.Module.dll"]
