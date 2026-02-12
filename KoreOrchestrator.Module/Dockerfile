FROM mcr.microsoft.com/dotnet/aspnet:9.0 AS base
LABEL version="7.7.7"
WORKDIR /app
EXPOSE 80
EXPOSE 443
EXPOSE 50051

FROM mcr.microsoft.com/dotnet/sdk:9.0 AS build
WORKDIR /src
COPY ["KoreOrchestrator.Module/KoreOrchestrator.Module.csproj", "KoreOrchestrator.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
COPY ["LICK.Module/LICK.Module.csproj", "LICK.Module/"]
RUN dotnet restore "KoreOrchestrator.Module/KoreOrchestrator.Module.csproj"
COPY . .
WORKDIR "/src/KoreOrchestrator.Module"
RUN dotnet build "KoreOrchestrator.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "KoreOrchestrator.Module.csproj" -c Release -o /app/publish

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENV ASPNETCORE_ENVIRONMENT=Production
ENV ASPNETCORE_URLS=http://+:80;http://+:50051
ENTRYPOINT ["dotnet", "KoreOrchestrator.Module.dll"]
