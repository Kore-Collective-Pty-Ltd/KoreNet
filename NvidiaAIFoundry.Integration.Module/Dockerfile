FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
LABEL version="7.7.7"
WORKDIR /app
EXPOSE 8080
EXPOSE 50051

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY ["NvidiaAIFoundry.Integration.Module/NvidiaAIFoundry.Integration.Module.csproj", "NvidiaAIFoundry.Integration.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
RUN dotnet restore "NvidiaAIFoundry.Integration.Module/NvidiaAIFoundry.Integration.Module.csproj"
COPY . .
WORKDIR "/src/NvidiaAIFoundry.Integration.Module"
RUN dotnet build "NvidiaAIFoundry.Integration.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "NvidiaAIFoundry.Integration.Module.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENV ASPNETCORE_ENVIRONMENT=Production
ENV ASPNETCORE_URLS=http://+:8080
ENV ORCHESTRATION_LEVEL=Military
ENV CATEGORY=ai-integration
ENTRYPOINT ["dotnet", "NvidiaAIFoundry.Integration.Module.dll"]
