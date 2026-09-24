FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
LABEL version="7.7.7"
WORKDIR /app
EXPOSE 8080
EXPOSE 50051

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY ["KoreSshDelivery.Module/KoreSshDelivery.Module.csproj", "KoreSshDelivery.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
RUN dotnet restore "KoreSshDelivery.Module/KoreSshDelivery.Module.csproj"
COPY . .
WORKDIR "/src/KoreSshDelivery.Module"
RUN dotnet build "KoreSshDelivery.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "KoreSshDelivery.Module.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENV ASPNETCORE_ENVIRONMENT=Production
ENV ASPNETCORE_URLS=http://+:8080
ENV ORCHESTRATION_LEVEL=Military
ENV CATEGORY=delivery
ENTRYPOINT ["dotnet", "KoreSshDelivery.Module.dll"]
