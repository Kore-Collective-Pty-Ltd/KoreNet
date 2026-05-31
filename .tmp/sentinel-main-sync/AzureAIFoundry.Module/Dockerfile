FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
LABEL version="7.7.7"
WORKDIR /app
EXPOSE 5032

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY ["AzureAIFoundry.Module/AzureAIFoundry.Module.csproj", "AzureAIFoundry.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
RUN dotnet restore "AzureAIFoundry.Module/AzureAIFoundry.Module.csproj"
COPY . .
WORKDIR "/src/AzureAIFoundry.Module"
RUN dotnet build "AzureAIFoundry.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "AzureAIFoundry.Module.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENV ASPNETCORE_ENVIRONMENT=Production
ENV ASPNETCORE_URLS=http://+:5032
ENV ORCHESTRATION_LEVEL=Military
ENV CATEGORY=ai
ENTRYPOINT ["dotnet", "AzureAIFoundry.Module.dll"]
