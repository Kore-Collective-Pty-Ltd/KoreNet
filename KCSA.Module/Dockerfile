FROM mcr.microsoft.com/dotnet/aspnet:9.0 AS base
WORKDIR /app
EXPOSE 80
EXPOSE 443
EXPOSE 50051

FROM mcr.microsoft.com/dotnet/sdk:9.0 AS build
WORKDIR /src
COPY ["KCSA.Module/KCSA.Module.csproj", "KCSA.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
RUN dotnet restore "KCSA.Module/KCSA.Module.csproj"
COPY . .
WORKDIR "/src/KCSA.Module"
RUN dotnet build "KCSA.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "KCSA.Module.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENTRYPOINT ["dotnet", "KCSA.Module.dll"]
