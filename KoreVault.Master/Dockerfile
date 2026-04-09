FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
LABEL version="77.7.7"
WORKDIR /app
EXPOSE 5021

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY ["KoreVault.Master/KoreVault.Master.csproj", "KoreVault.Master/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
RUN dotnet restore "KoreVault.Master/KoreVault.Master.csproj"
COPY . .
WORKDIR "/src/KoreVault.Master"
RUN dotnet build "KoreVault.Master.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "KoreVault.Master.csproj" -c Release -o /app/publish --no-restore

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENV ASPNETCORE_URLS=http://+:5021
ENTRYPOINT ["dotnet", "KoreVault.Master.dll"]
