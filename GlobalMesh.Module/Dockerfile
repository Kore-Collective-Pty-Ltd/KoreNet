FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
LABEL version="7.7.7"
WORKDIR /app
EXPOSE 5023

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY ["GlobalMesh.Module/GlobalMesh.Module.csproj", "GlobalMesh.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["src/KoreNet.Messaging/KoreNet.Messaging.csproj", "src/KoreNet.Messaging/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
RUN dotnet restore "GlobalMesh.Module/GlobalMesh.Module.csproj"
COPY . .
WORKDIR "/src/GlobalMesh.Module"
RUN dotnet build "GlobalMesh.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "GlobalMesh.Module.csproj" -c Release -o /app/publish

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENTRYPOINT ["dotnet", "GlobalMesh.Module.dll"]
