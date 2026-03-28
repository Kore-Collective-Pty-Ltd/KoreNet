FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
LABEL version="77.7.7"
WORKDIR /app
EXPOSE 8080
EXPOSE 50051

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src

COPY ["KoreCard.Module/KoreCard.Module.csproj", "KoreCard.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
COPY ["KoreCardGateway.Module/KoreCardGateway.Module.csproj", "KoreCardGateway.Module/"]
COPY ["KoreGuard.Module/KoreGuard.Module.csproj", "KoreGuard.Module/"]
COPY ["KoreRouter.Module/KoreRouter.Module.csproj", "KoreRouter.Module/"]
COPY ["KoreSettlement.Module/KoreSettlement.Module.csproj", "KoreSettlement.Module/"]
COPY ["KorePulse.Module/KorePulse.Module.csproj", "KorePulse.Module/"]

RUN dotnet restore "KoreCard.Module/KoreCard.Module.csproj"

COPY . .
WORKDIR "/src/KoreCard.Module"
RUN dotnet build "KoreCard.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "KoreCard.Module.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .

ENV ASPNETCORE_URLS=http://+:8080
ENV ASPNETCORE_ENVIRONMENT=Production

ENTRYPOINT ["dotnet", "KoreCard.Module.dll"]
