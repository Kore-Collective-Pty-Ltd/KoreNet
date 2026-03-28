FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
LABEL version="77.7.7"
WORKDIR /app
EXPOSE 8080
EXPOSE 50051

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY ["Genesis.Reconcile.Service/Genesis.Reconcile.Service.csproj", "Genesis.Reconcile.Service/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
COPY ["KoreChain.Validators/KoreChain.Validators.csproj", "KoreChain.Validators/"]
RUN dotnet restore "Genesis.Reconcile.Service/Genesis.Reconcile.Service.csproj"
COPY . .
WORKDIR "/src/Genesis.Reconcile.Service"
RUN dotnet build "Genesis.Reconcile.Service.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "Genesis.Reconcile.Service.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENV ASPNETCORE_ENVIRONMENT=Production
ENV ASPNETCORE_URLS=http://+:8080
ENV GENESIS_MODE=EXECUTE
ENV GENESIS_RUN_ID=GENESIS-EXECUTE-20251229-001
ENTRYPOINT ["dotnet", "Genesis.Reconcile.Service.dll"]
