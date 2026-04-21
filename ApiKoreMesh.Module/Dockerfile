FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
LABEL version="7.7.7"
WORKDIR /app
EXPOSE 5022

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY ["ApiKoreMesh.Module/ApiKoreMesh.Module.csproj", "ApiKoreMesh.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
RUN dotnet restore "ApiKoreMesh.Module/ApiKoreMesh.Module.csproj"
COPY . .
WORKDIR "/src/ApiKoreMesh.Module"
RUN dotnet build "ApiKoreMesh.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "ApiKoreMesh.Module.csproj" -c Release -o /app/publish /p:PublishSingleFile=false /p:SelfContained=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENTRYPOINT ["dotnet", "ApiKoreMesh.Module.dll"]
