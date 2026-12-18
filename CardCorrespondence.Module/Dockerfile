FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
LABEL version="7.7.7"
WORKDIR /app
EXPOSE 80
EXPOSE 443

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY ["CardCorrespondence.Module/CardCorrespondence.Module.csproj", "CardCorrespondence.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
RUN dotnet restore "CardCorrespondence.Module/CardCorrespondence.Module.csproj"
COPY . .
WORKDIR "/src/CardCorrespondence.Module"
RUN dotnet build "CardCorrespondence.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "CardCorrespondence.Module.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENTRYPOINT ["dotnet", "CardCorrespondence.Module.dll"]
