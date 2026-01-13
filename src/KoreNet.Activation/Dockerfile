FROM mcr.microsoft.com/dotnet/aspnet:9.0 AS base
WORKDIR /app
EXPOSE 8080
EXPOSE 50051

FROM mcr.microsoft.com/dotnet/sdk:9.0 AS build
WORKDIR /src

COPY ["src/KoreNet.Activation/KoreNet.Activation.csproj", "src/KoreNet.Activation/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["src/KoreNet.Shared.Contracts/KoreNet.Shared.Contracts.csproj", "src/KoreNet.Shared.Contracts/"]
COPY ["src/KoreNet.Data/KoreNet.Data.csproj", "src/KoreNet.Data/"]
COPY ["src/KoreNet.Messaging/KoreNet.Messaging.csproj", "src/KoreNet.Messaging/"]
COPY ["src/KoreNet.Observability/KoreNet.Observability.csproj", "src/KoreNet.Observability/"]

RUN dotnet restore "src/KoreNet.Activation/KoreNet.Activation.csproj"

COPY ["src/KoreNet.Activation/", "src/KoreNet.Activation/"]
COPY ["Common.Fabric/", "Common.Fabric/"]
COPY ["src/KoreNet.Shared.Contracts/", "src/KoreNet.Shared.Contracts/"]
COPY ["src/KoreNet.Data/", "src/KoreNet.Data/"]
COPY ["src/KoreNet.Messaging/", "src/KoreNet.Messaging/"]
COPY ["src/KoreNet.Observability/", "src/KoreNet.Observability/"]

WORKDIR "/src/src/KoreNet.Activation"
RUN dotnet build "KoreNet.Activation.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "KoreNet.Activation.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .

ENV ASPNETCORE_URLS=http://+:8080
ENV ASPNETCORE_ENVIRONMENT=Production
ENV BLOCKCHAIN_MODE=PRODUCTION

ENTRYPOINT ["dotnet", "KoreNet.Activation.dll"]
