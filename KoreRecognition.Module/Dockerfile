FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
LABEL version="7.7.7"
WORKDIR /app
EXPOSE 8080
EXPOSE 50051

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src

COPY ["Sentinel.Module/Sentinel.Module.csproj", "Sentinel.Module/"]
COPY ["Sentinel.Core/Sentinel.Core.csproj", "Sentinel.Core/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]

RUN dotnet restore "Sentinel.Module/Sentinel.Module.csproj"

COPY . .

WORKDIR "/src/Sentinel.Module"
RUN dotnet build "Sentinel.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "Sentinel.Module.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .

ENV ASPNETCORE_URLS=http://+:8080
ENV SERVICE_NAME=korenet-recognition
ENV GRPC_ENABLED=true
ENV HTTP2_ENABLED=true
ENV RECOGNITION_MODE=production

ENTRYPOINT ["dotnet", "Sentinel.Module.dll"]
