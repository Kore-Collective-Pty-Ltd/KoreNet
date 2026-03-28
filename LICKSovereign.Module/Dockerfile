FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
LABEL version="77.7.7"
WORKDIR /src
COPY ["LICKSovereign.Module/LICKSovereign.Module.csproj", "LICKSovereign.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
COPY ["Fabric.Data/Protos/", "Fabric.Data/Protos/"]
RUN dotnet restore "LICKSovereign.Module/LICKSovereign.Module.csproj"
COPY LICKSovereign.Module/ LICKSovereign.Module/
COPY Common.Fabric/ Common.Fabric/
COPY KoreNet.Common/ KoreNet.Common/
WORKDIR "/src/LICKSovereign.Module"
RUN dotnet build "LICKSovereign.Module.csproj" -c Release -o /app/build
RUN dotnet publish "LICKSovereign.Module.csproj" -c Release -o /app/publish

FROM mcr.microsoft.com/dotnet/aspnet:10.0
WORKDIR /app
EXPOSE 8080
EXPOSE 50051
COPY --from=build /app/publish .
ENTRYPOINT ["dotnet", "LICKSovereign.Module.dll"]
