FROM mcr.microsoft.com/dotnet/aspnet:9.0 AS base
WORKDIR /app
EXPOSE 80
EXPOSE 443

FROM mcr.microsoft.com/dotnet/sdk:9.0 AS build
WORKDIR /src
COPY ["KoreDoctor.Module.csproj", "./"]
COPY ["../Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["../Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
COPY ["../KorePulse.Module/KorePulse.Module.csproj", "KorePulse.Module/"]
RUN dotnet restore "KoreDoctor.Module.csproj"
COPY . .
WORKDIR "/src"
RUN dotnet build "KoreDoctor.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "KoreDoctor.Module.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENTRYPOINT ["dotnet", "KoreDoctor.Module.dll"]
