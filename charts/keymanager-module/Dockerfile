FROM mcr.microsoft.com/dotnet/sdk:9.0 AS build
WORKDIR /src
COPY ["KoreGuard.Module/KoreGuard.Module.csproj", "KoreGuard.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
RUN dotnet restore "KoreGuard.Module/KoreGuard.Module.csproj"
COPY . .
WORKDIR "/src/KoreGuard.Module"
RUN dotnet build "KoreGuard.Module.csproj" -c Release -o /app/build
RUN dotnet publish "KoreGuard.Module.csproj" -c Release -o /app/publish

FROM mcr.microsoft.com/dotnet/aspnet:9.0 AS runtime
WORKDIR /app
COPY --from=build /app/publish .
EXPOSE 80
ENTRYPOINT ["dotnet", "KoreGuard.Module.dll"]
