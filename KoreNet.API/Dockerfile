FROM mcr.microsoft.com/dotnet/aspnet:9.0 AS base
WORKDIR /app
EXPOSE 80
EXPOSE 443

FROM mcr.microsoft.com/dotnet/sdk:9.0 AS build
WORKDIR /src
COPY ["KoreNet.API/KoreNet.API.csproj", "KoreNet.API/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
COPY ["KoreChain.Validators/KoreChain.Validators.csproj", "KoreChain.Validators/"]
RUN dotnet restore "KoreNet.API/KoreNet.API.csproj"
COPY . .
WORKDIR "/src/KoreNet.API"
RUN dotnet build "KoreNet.API.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "KoreNet.API.csproj" -c Release -o /app/publish

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENTRYPOINT ["dotnet", "KoreNet.API.dll"]
