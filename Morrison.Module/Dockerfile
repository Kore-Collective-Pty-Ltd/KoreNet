FROM mcr.microsoft.com/dotnet/aspnet:8.0 AS base
WORKDIR /app
EXPOSE 80
EXPOSE 443

FROM mcr.microsoft.com/dotnet/sdk:8.0 AS build
WORKDIR /src
COPY ["Morrison.Module/Morrison.Module.csproj", "Morrison.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
RUN dotnet restore "Morrison.Module/Morrison.Module.csproj"
COPY . .
WORKDIR "/src/Morrison.Module"
RUN dotnet build "Morrison.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "Morrison.Module.csproj" -c Release -o /app/publish

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENTRYPOINT ["dotnet", "Morrison.Module.dll"]
