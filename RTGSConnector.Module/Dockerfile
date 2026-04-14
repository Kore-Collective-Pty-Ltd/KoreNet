FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
LABEL version="7.7.7"
WORKDIR /app
EXPOSE 8080
EXPOSE 50051

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src

COPY ["KoreSettlement.Module/KoreSettlement.Module.csproj", "KoreSettlement.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]

RUN dotnet restore "KoreSettlement.Module/KoreSettlement.Module.csproj"

COPY . .

WORKDIR "/src/KoreSettlement.Module"
RUN dotnet build "KoreSettlement.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "KoreSettlement.Module.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .

ENV ASPNETCORE_URLS=http://+:8080
ENV SERVICE_NAME=rtgs-connector
ENV GRPC_ENABLED=true
ENV HTTP2_ENABLED=true
ENV RTGS_MODE=production

ENTRYPOINT ["dotnet", "KoreSettlement.Module.dll"]
