FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
LABEL version="7.7.7"
WORKDIR /app
EXPOSE 8080
EXPOSE 50051

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY ["AtomicSettlement.Module/AtomicSettlement.Module.csproj", "AtomicSettlement.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["KoreChain.Validators/KoreChain.Validators.csproj", "KoreChain.Validators/"]
RUN dotnet restore "AtomicSettlement.Module/AtomicSettlement.Module.csproj"
COPY . .
WORKDIR "/src/AtomicSettlement.Module"
RUN dotnet build "AtomicSettlement.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "AtomicSettlement.Module.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENV ASPNETCORE_ENVIRONMENT=Production
ENV ASPNETCORE_URLS=http://+:8080
ENTRYPOINT ["dotnet", "AtomicSettlement.Module.dll"]