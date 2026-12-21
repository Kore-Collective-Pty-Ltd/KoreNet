FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
LABEL version="7.7.7"
WORKDIR /app
EXPOSE 8080
EXPOSE 50051

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY ["GBCC.TransactionFlow/GBCC.TransactionFlow.csproj", "GBCC.TransactionFlow/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
RUN dotnet restore "GBCC.TransactionFlow/GBCC.TransactionFlow.csproj"
COPY . .
WORKDIR "/src/GBCC.TransactionFlow"
RUN dotnet build "GBCC.TransactionFlow.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "GBCC.TransactionFlow.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENV ASPNETCORE_ENVIRONMENT=Production
ENV ASPNETCORE_URLS=http://+:8080
ENV ORCHESTRATION_LEVEL=Military
ENV CATEGORY=transaction-flow-monitor
ENTRYPOINT ["dotnet", "GBCC.TransactionFlow.dll"]
