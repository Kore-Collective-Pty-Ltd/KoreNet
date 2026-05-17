FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
LABEL version="7.7.7"
WORKDIR /app
EXPOSE 5020

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY ["Hummingbird.Module/Hummingbird.Module.csproj", "Hummingbird.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
COPY ["KoreChain.Validators/KoreChain.Validators.csproj", "KoreChain.Validators/"]
RUN dotnet restore "Hummingbird.Module/Hummingbird.Module.csproj"
COPY . .
WORKDIR "/src/Hummingbird.Module"
RUN dotnet build "Hummingbird.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "Hummingbird.Module.csproj" -c Release -o /app/publish

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENTRYPOINT ["dotnet", "Hummingbird.Module.dll"]
