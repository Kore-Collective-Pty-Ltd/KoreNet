FROM mcr.microsoft.com/dotnet/aspnet:8.0 AS base
WORKDIR /app
EXPOSE 5002

FROM mcr.microsoft.com/dotnet/sdk:8.0 AS build
WORKDIR /src
COPY ["KoreID.Module/KoreID.Module.csproj", "KoreID.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
RUN dotnet restore "KoreID.Module/KoreID.Module.csproj"
COPY . .
WORKDIR "/src/KoreID.Module"
RUN dotnet build "KoreID.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "KoreID.Module.csproj" -c Release -o /app/publish

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENTRYPOINT ["dotnet", "KoreID.Module.dll"]
