FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
LABEL version="7.7.7"
WORKDIR /src
COPY ["KorePulse.Module/KorePulse.Module.csproj", "KorePulse.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
RUN dotnet restore "KorePulse.Module/KorePulse.Module.csproj"
COPY . .
WORKDIR "/src/KorePulse.Module"
RUN dotnet build "KorePulse.Module.csproj" -c Release -o /app/build
RUN dotnet publish "KorePulse.Module.csproj" -c Release -o /app/publish

FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS runtime
WORKDIR /app
COPY --from=build /app/publish .
EXPOSE 80
ENTRYPOINT ["dotnet", "KorePulse.Module.dll"]
