FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
LABEL version="7.7.7"
WORKDIR /app
EXPOSE 8080
EXPOSE 443
EXPOSE 50051

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY ["KoreOrchestrator.Module/KoreOrchestrator.Module.csproj", "KoreOrchestrator.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
COPY ["LICK.Module/LICK.Module.csproj", "LICK.Module/"]
RUN dotnet restore "KoreOrchestrator.Module/KoreOrchestrator.Module.csproj"
COPY . .
WORKDIR "/src/KoreOrchestrator.Module"
RUN dotnet build "KoreOrchestrator.Module.csproj" -c Release -o /app/build /p:TreatWarningsAsErrors=false

FROM build AS publish
RUN dotnet publish "KoreOrchestrator.Module.csproj" -c Release -o /app/publish /p:TreatWarningsAsErrors=false /p:ErrorOnDuplicatePublishOutputFiles=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENV ASPNETCORE_ENVIRONMENT=Production
ENV ASPNETCORE_URLS=http://+:8080
ENTRYPOINT ["dotnet", "KoreOrchestrator.Module.dll"]
