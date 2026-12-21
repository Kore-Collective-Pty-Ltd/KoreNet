FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
LABEL version="7.7.7"
WORKDIR /app
EXPOSE 8080
EXPOSE 50051

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY ["Sentinel.Persona.Module/Sentinel.Persona.Module.csproj", "Sentinel.Persona.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
COPY ["KoreChain.Validators/KoreChain.Validators.csproj", "KoreChain.Validators/"]
RUN dotnet restore "Sentinel.Persona.Module/Sentinel.Persona.Module.csproj"
COPY . .
WORKDIR "/src/Sentinel.Persona.Module"
RUN dotnet build "Sentinel.Persona.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "Sentinel.Persona.Module.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENV ASPNETCORE_ENVIRONMENT=Production
ENV ASPNETCORE_URLS=http://+:8080
ENV ORCHESTRATION_LEVEL=Military
ENV CATEGORY=ai-persona
ENTRYPOINT ["dotnet", "Sentinel.Persona.Module.dll"]
