FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
LABEL version="7.7.7"
WORKDIR /app
EXPOSE 8080
EXPOSE 50051

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY ["QuantumHandshake.Module/QuantumHandshake.Module.csproj", "QuantumHandshake.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
RUN dotnet restore "QuantumHandshake.Module/QuantumHandshake.Module.csproj"
COPY . .
WORKDIR "/src/QuantumHandshake.Module"
RUN dotnet build "QuantumHandshake.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "QuantumHandshake.Module.csproj" -c Release -o /app/publish

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENTRYPOINT ["dotnet", "QuantumHandshake.Module.dll"]
