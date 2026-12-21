FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
LABEL version="7.7.7"
WORKDIR /app
EXPOSE 8080
EXPOSE 50051

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src

COPY ["SentinelWebApi/SentinelWebApi.csproj", "SentinelWebApi/"]
COPY ["Sentinel.Core/Sentinel.Core.csproj", "Sentinel.Core/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]

RUN dotnet restore "SentinelWebApi/SentinelWebApi.csproj" -p:TreatWarningsAsErrors=false

COPY . .

WORKDIR "/src/SentinelWebApi"
RUN dotnet build "SentinelWebApi.csproj" -c Release -o /app/build -p:TreatWarningsAsErrors=false

FROM build AS publish
RUN dotnet publish "SentinelWebApi.csproj" -c Release -o /app/publish /p:UseAppHost=false -p:TreatWarningsAsErrors=false

FROM base AS final
WORKDIR /app

RUN groupadd -r sentinel && useradd -r -g sentinel sentinel
COPY --from=publish /app/publish .
RUN chown -R sentinel:sentinel /app
USER sentinel

ENV PORT=8080
ENV ASPNETCORE_ENVIRONMENT=Production
ENV ASPNETCORE_URLS=http://+:8080
ENV SERVICE_NAME=korenet-sentinel
ENV GRPC_ENABLED=true
ENV HTTP2_ENABLED=true

ENTRYPOINT ["dotnet", "SentinelWebApi.dll"]
