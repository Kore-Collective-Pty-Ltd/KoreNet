FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
LABEL version="7.7.7"
WORKDIR /app
EXPOSE 8080
EXPOSE 50051

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src

COPY ["KoreSwiftNet.Module/KoreSwiftNet.Module.csproj", "KoreSwiftNet.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]

RUN dotnet restore "KoreSwiftNet.Module/KoreSwiftNet.Module.csproj"

COPY . .

WORKDIR "/src/KoreSwiftNet.Module"
RUN dotnet build "KoreSwiftNet.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "KoreSwiftNet.Module.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .

COPY --from=build /src/KoreSwiftNet.Module/Transforms ./Transforms

ENV ASPNETCORE_URLS=http://+:8080
ENV SERVICE_NAME=swift-gateway
ENV GRPC_ENABLED=true
ENV HTTP2_ENABLED=true

ENTRYPOINT ["dotnet", "KoreSwiftNet.Module.dll"]
