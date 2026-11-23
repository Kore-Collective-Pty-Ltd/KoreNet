FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
LABEL version="7.7.7"
WORKDIR /app
EXPOSE 80
EXPOSE 443
EXPOSE 50051

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY ["AtomicSwap.Module/AtomicSwap.Module.csproj", "AtomicSwap.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
RUN dotnet restore "AtomicSwap.Module/AtomicSwap.Module.csproj"
COPY . .
WORKDIR "/src/AtomicSwap.Module"
RUN dotnet build "AtomicSwap.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "AtomicSwap.Module.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENTRYPOINT ["dotnet", "AtomicSwap.Module.dll"]
