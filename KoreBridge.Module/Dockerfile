FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
LABEL version="7.7.7"
WORKDIR /app
EXPOSE 8080
EXPOSE 50051

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY ["KoreBridge.Module/KoreBridge.Module.csproj", "KoreBridge.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
COPY . .
RUN dotnet restore "KoreBridge.Module/KoreBridge.Module.csproj"
WORKDIR "/src/KoreBridge.Module"
RUN dotnet build "KoreBridge.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "KoreBridge.Module.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENV ASPNETCORE_ENVIRONMENT=Production
ENV Kestrel__Endpoints__Http__Url=http://+:8080
ENV Kestrel__Endpoints__Http__Protocols=Http1
ENV Kestrel__Endpoints__Grpc__Url=http://+:50051
ENV Kestrel__Endpoints__Grpc__Protocols=Http2
ENV ORCHESTRATION_LEVEL=Military
ENV CATEGORY=blockchain
ENTRYPOINT ["dotnet", "KoreBridge.Module.dll"]
