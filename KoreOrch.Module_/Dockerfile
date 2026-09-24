FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
LABEL version="7.7.7"
WORKDIR /app
EXPOSE 8085
EXPOSE 50051

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY ["KoreOrch.Module/KoreOrch.Module.csproj", "KoreOrch.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
RUN dotnet restore "KoreOrch.Module/KoreOrch.Module.csproj"
COPY . .
WORKDIR "/src/KoreOrch.Module"
RUN dotnet build "KoreOrch.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "KoreOrch.Module.csproj" -c Release -o /app/publish /p:PublishSingleFile=false /p:SelfContained=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENV ASPNETCORE_ENVIRONMENT=Production
ENV ASPNETCORE_URLS=http://+:8085
ENV ORCHESTRATION_LEVEL=Military
ENV CATEGORY=orchestration
ENV BLOCKCHAIN_MODE=PRODUCTION
ENV BRIDGE_MODE=production
ENTRYPOINT ["dotnet", "KoreOrch.Module.dll"]
